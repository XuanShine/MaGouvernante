"""Le super-administrateur crée les administrateurs et choisit leurs hôtels. Il ne voit pas les autres comptes."""

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import super_admin
from ma_gouvernante.db import SessionDb
from ma_gouvernante.erreurs import champ_invalide, introuvable
from ma_gouvernante.services import comptes

routeur = APIRouter(prefix="/administrateurs", tags=["Administrateurs"], dependencies=[Depends(super_admin)])


def _est_administrateur(utilisateur: m.Utilisateur, membres: list[m.Membre]) -> bool:
    """Sans hôtel, un compte ne peut être qu'à un administrateur : les autres sont créés dans le leur."""
    return not utilisateur.super_admin and (not membres or any(x.role == m.RoleMembre.admin for x in membres))


def _administres(membres: list[m.Membre]) -> dict[int, m.Membre]:
    return {x.hotel_id: x for x in membres if x.role == m.RoleMembre.admin and x.actif}


def _presenter(utilisateur: m.Utilisateur, membres: list[m.Membre]) -> s.Administrateur:
    return s.Administrateur(
        utilisateur_id=utilisateur.id,
        identifiant=utilisateur.identifiant,
        nom=utilisateur.nom,
        email=utilisateur.email,
        hotel_ids=sorted(_administres(membres)),
    )


def _membres_de(db: Session, utilisateur: m.Utilisateur) -> list[m.Membre]:
    return list(db.exec(select(m.Membre).where(m.Membre.utilisateur_id == utilisateur.id)))


def _affecter(db: Session, utilisateur: m.Utilisateur, voulus: set[int]) -> None:
    if voulus - set(db.exec(select(m.Hotel.id).where(m.Hotel.id.in_(voulus)))):
        raise champ_invalide("hotel_ids", "Hôtel inconnu")
    membres = _membres_de(db, utilisateur)
    par_hotel = {x.hotel_id: x for x in membres}
    for hotel_id in voulus:
        membre = par_hotel.get(hotel_id) or m.Membre(hotel_id=hotel_id, utilisateur_id=utilisateur.id)
        membre.role, membre.actif = m.RoleMembre.admin, True
        db.add(membre)
    for hotel_id, membre in _administres(membres).items():
        if hotel_id not in voulus:
            # Supprimé, pas désactivé : l'hôtel quitté n'a plus à voir cette personne dans son équipe.
            db.delete(membre)


@routeur.get("")
def lister_administrateurs(db: SessionDb) -> list[s.Administrateur]:
    par_compte: dict[int, list[m.Membre]] = {}
    for membre in db.exec(select(m.Membre)):
        par_compte.setdefault(membre.utilisateur_id, []).append(membre)
    comptes_ = [(u, par_compte.get(u.id, [])) for u in db.exec(select(m.Utilisateur))]
    return [
        _presenter(utilisateur, membres)
        for utilisateur, membres in sorted(comptes_, key=lambda x: x[0].nom.casefold())
        if _est_administrateur(utilisateur, membres)
    ]


@routeur.post("", status_code=201)
def creer_administrateur(corps: s.AdministrateurCreation, db: SessionDb) -> s.Administrateur:
    utilisateur = comptes.creer(db, corps)
    _affecter(db, utilisateur, set(corps.hotel_ids))
    db.commit()
    return _presenter(utilisateur, _membres_de(db, utilisateur))


@routeur.patch("/{utilisateur_id}")
def modifier_administrateur(
    utilisateur_id: int, corps: s.AdministrateurModification, db: SessionDb
) -> s.Administrateur:
    utilisateur = db.get(m.Utilisateur, utilisateur_id)
    if utilisateur is None or not _est_administrateur(utilisateur, _membres_de(db, utilisateur)):
        raise introuvable("Administrateur")
    valeurs = corps.fournis()
    hotel_ids = valeurs.pop("hotel_ids", None)
    comptes.modifier(db, utilisateur, valeurs)
    if hotel_ids is not None:
        _affecter(db, utilisateur, set(hotel_ids))
    db.commit()
    return _presenter(utilisateur, _membres_de(db, utilisateur))
