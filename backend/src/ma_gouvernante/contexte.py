"""Qui appelle, sur quel hôtel, avec quels droits ; et la trace de ce que la requête change."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import update
from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante.db import SessionDb, maintenant
from ma_gouvernante.diffusion import diffuseur
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide, introuvable
from ma_gouvernante.regles import Permission, jour_courant, permissions_de, pointe_aujourd_hui
from ma_gouvernante.securite import PREFIXE_CLE_API, empreinte

NOM_COOKIE = "mg_session"
Roles = frozenset[m.RoleMembre]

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
    def nature(self) -> m.NatureAuteur:
        return m.NatureAuteur.cle_api if self.cle else m.NatureAuteur.utilisateur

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
        # À la minute près : un PMS interroge l'historique en boucle, inutile d'écrire à chaque fois.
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


def _roles_de(cle: m.CleApi) -> Roles:
    return frozenset(map(m.RoleMembre, cle.roles))


def acces_hotels(db: Session, acteur: Acteur) -> list[tuple[m.Hotel, Roles]]:
    """Hôtels en activité où l'acteur a un rôle, par nom."""
    if acteur.cle:
        lignes = [(h, _roles_de(acteur.cle)) for h in db.exec(select(m.Hotel).where(m.Hotel.id == acteur.cle.hotel_id))]
    elif acteur.super_admin:
        lignes = [(h, frozenset({m.RoleMembre.admin})) for h in db.exec(select(m.Hotel))]
    else:
        lignes = [
            (hotel, frozenset({role}))
            for hotel, role in db.exec(
                select(m.Hotel, m.Membre.role)
                .join(m.Membre, m.Membre.hotel_id == m.Hotel.id)
                .where(m.Membre.utilisateur_id == acteur.id, m.Membre.actif.is_(True))
            )
        ]
    return sorted(((h, r) for h, r in lignes if h.actif), key=lambda ligne: ligne[0].nom.casefold())


def roles_dans_hotel(db: Session, acteur: Acteur, hotel_id: int) -> tuple[m.Hotel, Roles]:
    """Un hôtel inaccessible est « introuvable » : on ne confirme pas qu'il existe."""
    hotel = db.get(m.Hotel, hotel_id)
    if hotel is not None and acteur.super_admin:
        return hotel, frozenset({m.RoleMembre.admin})
    if hotel is not None and hotel.actif:
        if acteur.cle and acteur.cle.hotel_id == hotel_id:
            return hotel, _roles_de(acteur.cle)
        if acteur.utilisateur:
            role = db.exec(
                select(m.Membre.role).where(
                    m.Membre.hotel_id == hotel_id,
                    m.Membre.utilisateur_id == acteur.id,
                    m.Membre.actif.is_(True),
                )
            ).first()
            if role:
                return hotel, frozenset({role})
    raise introuvable("Hôtel")


def doit_pointer(acteur: Acteur, hotel: m.Hotel, roles: Roles) -> bool:
    return not acteur.cle and not acteur.super_admin and not roles.isdisjoint(hotel.roles_pointage)


def dernier_pointage(db: Session, acteur: Acteur, hotel: m.Hotel) -> m.Pointage | None:
    return db.exec(
        select(m.Pointage)
        .where(m.Pointage.hotel_id == hotel.id, m.Pointage.auteur_id == acteur.id)
        .order_by(m.Pointage.instant.desc(), m.Pointage.id.desc())
        .limit(1)
    ).first()


def exiger_presence(db: Session, acteur: Acteur, hotel: m.Hotel, roles: Roles) -> None:
    if not doit_pointer(acteur, hotel, roles):
        return
    dernier = dernier_pointage(db, acteur, hotel)
    if not pointe_aujourd_hui(dernier, m.TypePointage.arrivee, hotel.fuseau_horaire):
        raise Erreur(CodeErreur.pointage_requis, "Pointez votre arrivée pour continuer")


@dataclass
class Contexte:
    db: Session
    acteur: Acteur
    hotel: m.Hotel
    roles: Roles
    _lignes: list[m.Historique] = field(default_factory=list)
    _verrouille: bool = False

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_de(self.roles, cle_api=self.acteur.cle is not None)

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

    def verrouiller(self) -> None:
        """Une seule écriture à la fois par hôtel, jusqu'à la fin de la transaction.

        À appeler avant de lire ce qu'on va modifier. C'est aussi ce qui garantit l'ordre de l'historique :
        sinon la ligne 11 pourrait devenir visible avant la 10, et un lecteur arrêté au curseur 11 ne
        verrait jamais la 10.
        """
        if self._verrouille:
            return
        with self.db.no_autoflush:
            self.db.exec(
                update(m.Hotel)
                .where(m.Hotel.id == self.hotel.id)
                .values(actif=m.Hotel.actif)
                .execution_options(synchronize_session=False)
            )
        self._verrouille = True

    def journaliser(
        self,
        action: m.ActionHistorique,
        *,
        chambre_id: int | None = None,
        fiche_id: int | None = None,
        signalement_id: int | None = None,
        quand: datetime | None = None,
        **details: Any,
    ) -> None:
        self._lignes.append(
            m.Historique(
                hotel_id=self.hotel.id,
                action=action,
                auteur_nature=self.acteur.nature,
                auteur_id=self.acteur.id,
                auteur_nom=self.acteur.nom,
                chambre_id=chambre_id,
                fiche_id=fiche_id,
                signalement_id=signalement_id,
                details=details,
                cree_le=quand or maintenant(),
            )
        )

    def valider(self) -> None:
        """Enregistre les changements et leur trace dans la même transaction, puis prévient les flux."""
        if self._lignes:
            self.verrouiller()
            self.db.add_all(self._lignes)
        self.db.commit()
        self._verrouille = False
        if self._lignes:
            diffuseur.signaler(self.hotel.id)
            self._lignes = []


def contexte(*permissions: Permission, presence: bool = True) -> Callable[..., Contexte]:
    def _contexte(hotel_id: int, db: SessionDb, acteur: ActeurCourant) -> Contexte:
        hotel, roles = roles_dans_hotel(db, acteur, hotel_id)
        ctx = Contexte(db=db, acteur=acteur, hotel=hotel, roles=roles)
        ctx.exiger(*permissions)
        if presence:
            exiger_presence(db, acteur, hotel, roles)
        return ctx

    return _contexte


# Tout membre de l'hôtel, quel que soit son rôle.
ContexteHotel = Annotated[Contexte, Depends(contexte())]


def moment_reel(effectue_le: datetime | None) -> datetime:
    """Heure déclarée par le téléphone, jamais dans le futur."""
    instant = maintenant()
    return min(effectue_le, instant) if effectue_le else instant
