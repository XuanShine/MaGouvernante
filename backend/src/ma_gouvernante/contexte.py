"""Qui appelle, sur quel hôtel, avec quels droits ; et le journal de ce que la requête change."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func
from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante.db import SessionDb, maintenant
from ma_gouvernante.diffusion import diffuseur
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide, introuvable
from ma_gouvernante.securite import PREFIXE_CLE_API, empreinte
from ma_gouvernante.workflow import Permission, RoleAcces, jour_courant, permissions_du_role

NOM_COOKIE = "mg_session"
_VERROU_JOURNAL = 0x4D47  # « MG », espace de noms des verrous consultatifs PostgreSQL

_cookie = APIKeyCookie(name=NOM_COOKIE, scheme_name="cookieSession", auto_error=False)
_porteur = HTTPBearer(scheme_name="jetonPorteur", auto_error=False)

CookieRecu = Annotated[str | None, Depends(_cookie)]
PorteurRecu = Annotated[HTTPAuthorizationCredentials | None, Depends(_porteur)]


@dataclass(frozen=True)
class Acteur:
    """Une personne connectée ou un logiciel muni d'une clé API."""

    nom: str
    utilisateur: m.Utilisateur | None = None
    session: m.SessionConnexion | None = None
    cle: m.CleApi | None = None

    @property
    def nature(self) -> m.NatureActeur:
        return m.NatureActeur.cle_api if self.cle else m.NatureActeur.utilisateur

    @property
    def id(self) -> int:
        return (self.cle or self.utilisateur).id

    @property
    def utilisateur_id(self) -> int | None:
        return self.utilisateur.id if self.utilisateur else None

    @property
    def super_admin(self) -> bool:
        return self.utilisateur is not None and self.utilisateur.super_admin


def identifier(db: Session, cookie: str | None, porteur: HTTPAuthorizationCredentials | None) -> Acteur:
    jeton = porteur.credentials if porteur else cookie
    if not jeton:
        raise Erreur(CodeErreur.non_authentifie, "Connexion requise")

    if jeton.startswith(PREFIXE_CLE_API):
        cle = db.exec(
            select(m.CleApi).where(m.CleApi.cle_hash == empreinte(jeton), m.CleApi.revoquee_le.is_(None))
        ).first()
        if cle is None:
            raise Erreur(CodeErreur.non_authentifie, "Clé API inconnue ou révoquée")
        # À la minute près : un PMS interroge le journal en boucle, inutile d'écrire à chaque fois.
        if cle.derniere_utilisation_le is None or maintenant() - cle.derniere_utilisation_le > timedelta(minutes=1):
            cle.derniere_utilisation_le = maintenant()
            db.commit()
        return Acteur(nom=cle.nom, cle=cle)

    ligne = db.exec(
        select(m.SessionConnexion, m.Utilisateur)
        .join(m.Utilisateur, m.Utilisateur.id == m.SessionConnexion.utilisateur_id)
        .where(m.SessionConnexion.jeton_hash == empreinte(jeton), m.SessionConnexion.expire_le > maintenant())
    ).first()
    if ligne is None:
        raise Erreur(CodeErreur.non_authentifie, "Session expirée, reconnectez-vous")
    session, utilisateur = ligne
    return Acteur(nom=utilisateur.nom, utilisateur=utilisateur, session=session)


def _acteur(db: SessionDb, cookie: CookieRecu, porteur: PorteurRecu) -> Acteur:
    return identifier(db, cookie, porteur)


ActeurCourant = Annotated[Acteur, Depends(_acteur)]


def _personne(acteur: ActeurCourant) -> Acteur:
    if acteur.utilisateur is None:
        raise Erreur(CodeErreur.acces_refuse, "Réservé aux personnes connectées, pas aux clés API")
    return acteur


PersonneCourante = Annotated[Acteur, Depends(_personne)]


def acces_hotels(db: Session, acteur: Acteur) -> list[tuple[m.Hotel, RoleAcces]]:
    """Hôtels en activité où l'acteur a un rôle, par nom."""
    if acteur.cle:
        lignes = [(h, RoleAcces.pms) for h in db.exec(select(m.Hotel).where(m.Hotel.id == acteur.cle.hotel_id))]
    elif acteur.super_admin:
        lignes = [(h, RoleAcces.admin) for h in db.exec(select(m.Hotel))]
    else:
        lignes = [
            (hotel, RoleAcces(role))
            for hotel, role in db.exec(
                select(m.Hotel, m.Membre.role)
                .join(m.Membre, m.Membre.hotel_id == m.Hotel.id)
                .where(m.Membre.utilisateur_id == acteur.id, m.Membre.actif.is_(True))
            )
        ]
    return sorted(((h, r) for h, r in lignes if h.actif), key=lambda ligne: ligne[0].nom.casefold())


def role_dans_hotel(db: Session, acteur: Acteur, hotel_id: int) -> tuple[m.Hotel, RoleAcces]:
    """Un hôtel inaccessible est « introuvable » : on ne confirme pas qu'il existe."""
    hotel = db.get(m.Hotel, hotel_id)
    if hotel is not None and acteur.super_admin:
        return hotel, RoleAcces.admin
    if hotel is not None and hotel.actif:
        if acteur.cle and acteur.cle.hotel_id == hotel_id:
            return hotel, RoleAcces.pms
        if acteur.utilisateur:
            role = db.exec(
                select(m.Membre.role).where(
                    m.Membre.hotel_id == hotel_id,
                    m.Membre.utilisateur_id == acteur.id,
                    m.Membre.actif.is_(True),
                )
            ).first()
            if role:
                return hotel, RoleAcces(role)
    raise introuvable("Hôtel")


@dataclass
class Contexte:
    db: Session
    acteur: Acteur
    hotel: m.Hotel
    role: RoleAcces
    _evenements: list[m.Evenement] = field(default_factory=list)

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_du_role(self.role, afficher_nom_client=self.hotel.afficher_nom_client)

    def exiger(self, *permissions: Permission) -> None:
        if not self.permissions.issuperset(permissions):
            raise Erreur(CodeErreur.acces_refuse, "Votre rôle ne permet pas cette action")

    def aujourd_hui(self) -> date:
        return jour_courant(self.hotel.fuseau_horaire)

    def trouver[T](self, table: type[T], identifiant: int, quoi: str) -> T:
        """Charge un objet en vérifiant qu'il appartient bien à l'hôtel de la requête."""
        objet = self.db.get(table, identifiant)
        if objet is None or objet.hotel_id != self.hotel.id:
            raise introuvable(quoi)
        return objet

    def chambre(self, chambre_id: int) -> m.Chambre:
        chambre = self.trouver(m.Chambre, chambre_id, "Chambre")
        if chambre.archivee:
            raise introuvable("Chambre")
        return chambre

    def verifier_etage(self, etage_id: int) -> None:
        """Pour un étage donné dans le corps d'une requête."""
        etage = self.db.get(m.Etage, etage_id)
        if etage is None or etage.hotel_id != self.hotel.id:
            raise champ_invalide("etage_id", "Étage inconnu")

    def journaliser(
        self,
        type_: m.TypeEvenement,
        *,
        chambre_id: int | None = None,
        jour: date | None = None,
        effectue_le: datetime | None = None,
        **donnees: Any,
    ) -> None:
        self._evenements.append(
            m.Evenement(
                hotel_id=self.hotel.id,
                type=type_,
                chambre_id=chambre_id,
                jour=jour,
                acteur_nature=self.acteur.nature,
                acteur_id=self.acteur.id,
                acteur_nom=self.acteur.nom,
                donnees=donnees,
                effectue_le=effectue_le or maintenant(),
            )
        )

    def valider(self) -> None:
        """Enregistre les changements et leur trace dans la même transaction, puis prévient les flux."""
        if self._evenements:
            if self.db.get_bind().dialect.name == "postgresql":
                # Sans ce verrou, l'événement 11 pourrait être visible avant le 10, et un lecteur
                # arrêté au curseur 11 ne verrait jamais le 10.
                self.db.exec(select(func.pg_advisory_xact_lock(_VERROU_JOURNAL, self.hotel.id)))
            self.db.add_all(self._evenements)
        self.db.commit()
        if self._evenements:
            diffuseur.signaler(self.hotel.id)
            self._evenements = []


def contexte(*permissions: Permission) -> Callable[..., Contexte]:
    def _contexte(hotel_id: int, db: SessionDb, acteur: ActeurCourant) -> Contexte:
        hotel, role = role_dans_hotel(db, acteur, hotel_id)
        ctx = Contexte(db=db, acteur=acteur, hotel=hotel, role=role)
        ctx.exiger(*permissions)
        return ctx

    return _contexte


# Tout membre de l'hôtel, quel que soit son rôle.
ContexteHotel = Annotated[Contexte, Depends(contexte())]


def moment_reel(effectue_le: datetime | None) -> datetime:
    """Heure déclarée par le téléphone, jamais dans le futur."""
    instant = maintenant()
    return min(effectue_le, instant) if effectue_le else instant
