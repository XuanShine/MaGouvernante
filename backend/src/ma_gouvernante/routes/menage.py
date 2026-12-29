from typing import Annotated

from fastapi import APIRouter, Depends

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, contexte, moment_reel
from ma_gouvernante.idempotence import Idempotence, Rejouable
from ma_gouvernante.regles import Permission
from ma_gouvernante.services import fiches as service

routeur = APIRouter(prefix="/hotels/{hotel_id}/programmes/{jour}/fiches/{chambre_id}", tags=["Ménage"])
ContexteMenage = Annotated[Contexte, Depends(contexte(Permission.menages_faire))]


def _fiche(ctx: Contexte, jour: s.Jour, chambre_id: int) -> m.FicheMenage:
    service.verifier_jour_venu(ctx, jour)
    chambre = ctx.chambre(chambre_id)
    ctx.verrouiller()
    return service.trouver_fiche(ctx, chambre, jour)


def _repondre(ctx: Contexte, fiche: m.FicheMenage, rejouable: Idempotence, statut: int) -> s.FicheMenage:
    ctx.db.flush()
    reponse = service.presenter_fiche(ctx, fiche)
    rejouable.retenir(reponse, statut)
    ctx.valider()
    return reponse


@routeur.post("/menages", status_code=201)
def commencer_menage(
    jour: s.Jour, chambre_id: int, corps: s.Geste, ctx: ContexteMenage, rejouable: Rejouable
) -> s.FicheMenage:
    if connue := rejouable.reponse_connue(corps):
        return connue
    fiche = _fiche(ctx, jour, chambre_id)
    service.commencer(ctx, fiche, moment_reel(corps.effectue_le))
    return _repondre(ctx, fiche, rejouable, 201)


@routeur.post("/menages/fin")
def finir_menage(
    jour: s.Jour, chambre_id: int, corps: s.Geste, ctx: ContexteMenage, rejouable: Rejouable
) -> s.FicheMenage:
    if connue := rejouable.reponse_connue(corps):
        return connue
    fiche = _fiche(ctx, jour, chambre_id)
    service.finir(ctx, fiche, moment_reel(corps.effectue_le))
    return _repondre(ctx, fiche, rejouable, 200)


@routeur.delete("/menages/en-cours")
def annuler_menage(jour: s.Jour, chambre_id: int, ctx: ContexteMenage, rejouable: Rejouable) -> s.FicheMenage:
    if connue := rejouable.reponse_connue():
        return connue
    fiche = _fiche(ctx, jour, chambre_id)
    service.annuler(ctx, fiche)
    return _repondre(ctx, fiche, rejouable, 200)


@routeur.post("/verifications", status_code=201)
def verifier_chambre(
    jour: s.Jour,
    chambre_id: int,
    corps: s.VerificationCreation,
    ctx: Annotated[Contexte, Depends(contexte(Permission.verifications_faire))],
    rejouable: Rejouable,
) -> s.VerificationEnregistree:
    if connue := rejouable.reponse_connue(corps):
        return connue
    fiche = _fiche(ctx, jour, chambre_id)
    verification = service.verifier(ctx, fiche, corps, moment_reel(corps.effectue_le))
    presentee = service.presenter_fiche(ctx, fiche)
    reponse = s.VerificationEnregistree(
        verification=next(v for v in presentee.verifications if v.id == verification.id), fiche=presentee
    )
    rejouable.retenir(reponse, 201)
    ctx.valider()
    return reponse
