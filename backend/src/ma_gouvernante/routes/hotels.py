from typing import Annotated
from zoneinfo import available_timezones

from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import ActeurCourant, Contexte, ContexteHotel, acces_hotels, contexte, super_admin
from ma_gouvernante.db import SessionDb
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide, introuvable
from ma_gouvernante.regles import REGLABLES, Permission

routeur = APIRouter(tags=["Hôtels"])


def _verifier_fuseau(fuseau: str) -> None:
    if fuseau not in available_timezones():
        raise champ_invalide("fuseau_horaire", f"Fuseau horaire inconnu : {fuseau}")


@routeur.get("/hotels")
def lister_hotels(db: SessionDb, acteur: ActeurCourant) -> list[s.Hotel]:
    if acteur.super_admin:
        hotels = sorted(db.exec(select(m.Hotel)), key=lambda h: h.nom.casefold())
    else:
        hotels = [hotel for hotel, _roles in acces_hotels(db, acteur)]
    return [s.Hotel.model_validate(h) for h in hotels]


@routeur.post("/hotels", status_code=201, dependencies=[Depends(super_admin)])
def creer_hotel(corps: s.HotelCreation, db: SessionDb) -> s.Hotel:
    _verifier_fuseau(corps.fuseau_horaire)
    hotel = m.Hotel(**corps.model_dump())
    db.add(hotel)
    try:
        db.commit()
    except IntegrityError as erreur:
        raise Erreur(CodeErreur.doublon, f"L'identifiant « {corps.slug} » est déjà pris") from erreur
    return s.Hotel.model_validate(hotel)


@routeur.get("/hotels/{hotel_id}")
def lire_hotel(ctx: ContexteHotel) -> s.Hotel:
    return s.Hotel.model_validate(ctx.hotel)


def _contexte_reglages(hotel_id: int, db: SessionDb, acteur: ActeurCourant) -> Contexte:
    """Seule adresse d'un hôtel ouverte au super-administrateur, et sans aucun des droits qu'on a dedans."""
    if not acteur.super_admin:
        return contexte(Permission.hotel_configurer)(hotel_id, db, acteur)
    hotel = db.get(m.Hotel, hotel_id)
    if hotel is None:
        raise introuvable("Hôtel")
    return Contexte(db=db, acteur=acteur, hotel=hotel, roles=frozenset())


@routeur.patch("/hotels/{hotel_id}")
def modifier_hotel(corps: s.HotelModification, ctx: Annotated[Contexte, Depends(_contexte_reglages)]) -> s.Hotel:
    valeurs = corps.fournis()
    if ctx.acteur.super_admin and valeurs.keys() - {"actif"}:
        raise Erreur(CodeErreur.acces_refuse, "Ces réglages appartiennent à l'administrateur de l'hôtel")
    if "actif" in valeurs and not ctx.acteur.super_admin:
        raise Erreur(CodeErreur.acces_refuse, "Seul un super-administrateur peut activer ou désactiver un hôtel")
    if "fuseau_horaire" in valeurs:
        _verifier_fuseau(corps.fuseau_horaire)
    for champ in valeurs.keys() & {"roles_pointage", *REGLABLES.values()}:
        # Une gouvernante pourrait sinon se dispenser de pointer, ou se rendre un droit qu'on lui a retiré.
        ctx.exiger(Permission.roles_configurer)
        valeurs[champ] = [role for role in m.RoleMembre if role in valeurs[champ]]
    ctx.hotel.sqlmodel_update(valeurs)
    ctx.journaliser(m.ActionHistorique.hotel_modifie, champs=sorted(valeurs))
    ctx.valider()
    return s.Hotel.model_validate(ctx.hotel)
