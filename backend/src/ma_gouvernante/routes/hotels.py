from typing import Annotated
from zoneinfo import available_timezones

from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import ActeurCourant, Contexte, ContexteHotel, acces_hotels, contexte
from ma_gouvernante.db import SessionDb
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide
from ma_gouvernante.workflow import Permission, etapes_suivantes

routeur = APIRouter(tags=["Hôtels"])


def _verifier_fuseau(fuseau: str) -> None:
    if fuseau not in available_timezones():
        raise champ_invalide("fuseau_horaire", f"Fuseau horaire inconnu : {fuseau}")


@routeur.get("/hotels")
def lister_hotels(db: SessionDb, acteur: ActeurCourant) -> list[s.Hotel]:
    if acteur.super_admin:
        hotels = sorted(db.exec(select(m.Hotel)), key=lambda h: h.nom.casefold())
    else:
        hotels = [hotel for hotel, _role in acces_hotels(db, acteur)]
    return [s.Hotel.model_validate(h) for h in hotels]


@routeur.post("/hotels", status_code=201)
def creer_hotel(corps: s.HotelCreation, db: SessionDb, acteur: ActeurCourant) -> s.Hotel:
    if not acteur.super_admin:
        raise Erreur(CodeErreur.acces_refuse, "Réservé au super-administrateur")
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


@routeur.patch("/hotels/{hotel_id}")
def modifier_hotel(
    corps: s.HotelModification, ctx: Annotated[Contexte, Depends(contexte(Permission.hotel_configurer))]
) -> s.Hotel:
    valeurs = corps.fournis()
    if "actif" in valeurs and not ctx.acteur.super_admin:
        raise Erreur(CodeErreur.acces_refuse, "Seul un super-administrateur peut activer ou désactiver un hôtel")
    if "fuseau_horaire" in valeurs:
        _verifier_fuseau(corps.fuseau_horaire)
    ctx.hotel.sqlmodel_update(valeurs)
    ctx.journaliser(m.TypeEvenement.hotel_modifie, champs=sorted(valeurs))
    ctx.valider()
    return s.Hotel.model_validate(ctx.hotel)


@routeur.get("/hotels/{hotel_id}/workflow")
def lire_workflow(ctx: ContexteHotel) -> s.Workflow:
    controle = ctx.hotel.controle_obligatoire
    etapes = {statut: etapes_suivantes(ctx.role, statut, controle_obligatoire=controle) for statut in m.StatutMenage}
    return s.Workflow(
        controle_obligatoire=controle,
        etapes=[
            s.EtapeWorkflow(statut=statut, principale=e.principale, autres=list(e.autres))
            for statut, e in etapes.items()
        ],
    )
