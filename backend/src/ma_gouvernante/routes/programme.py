from typing import Annotated

from fastapi import APIRouter, Depends

from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, ContexteHotel, contexte
from ma_gouvernante.erreurs import champ_invalide, introuvable
from ma_gouvernante.regles import Permission
from ma_gouvernante.routes.structure import chambres_de, etages_de
from ma_gouvernante.services import fiches as service
from ma_gouvernante.services import signalements
from ma_gouvernante.services.historique import dernier_curseur

routeur = APIRouter(prefix="/hotels/{hotel_id}/programmes/{jour}", tags=["Programme"])


@routeur.get("")
def lire_programme(jour: s.Jour, ctx: ContexteHotel) -> s.Programme:
    # Le curseur d'abord : un changement concurrent sera relu une fois de trop, jamais oublié.
    curseur = dernier_curseur(ctx.db, ctx.hotel.id)
    chambres = chambres_de(ctx)
    fiches = service.charger_fiches(ctx, jour)
    return s.Programme(
        hotel_id=ctx.hotel.id,
        jour=jour,
        curseur=curseur,
        etages=[s.Etage.model_validate(e) for e in etages_de(ctx)],
        chambres=[s.Chambre.model_validate(c) for c in chambres],
        fiches=service.presenter_fiches(ctx, [fiches[c.id] for c in chambres if c.id in fiches]),
        affectables=service.lire_affectables(ctx),
        signalements=signalements.a_traiter(ctx),
    )


@routeur.patch("")
def preparer_programme(
    jour: s.Jour,
    corps: s.ProgrammePreparation,
    ctx: Annotated[Contexte, Depends(contexte(Permission.fiches_gerer))],
) -> s.Programme:
    citees = [f.chambre_id for f in corps.fiches] + corps.supprimer
    if len(set(citees)) != len(citees):
        raise champ_invalide("fiches", "Une même chambre apparaît plusieurs fois")
    chambres = {c.id: c for c in chambres_de(ctx)}
    if inconnues := set(citees) - chambres.keys():
        raise champ_invalide("fiches", f"Chambres inconnues : {', '.join(map(str, sorted(inconnues)))}")
    recues = {f.chambre_id: f.model_dump(exclude_unset=True, exclude={"chambre_id"}) for f in corps.fiches}
    service.exiger_droits(ctx, {champ for valeurs in recues.values() for champ in valeurs})

    ctx.verrouiller()
    fiches = service.charger_fiches(ctx, jour, citees)
    for chambre_id in corps.supprimer:
        if chambre_id in fiches:
            service.supprimer(ctx, chambres[chambre_id], fiches[chambre_id])
    for chambre_id, valeurs in recues.items():
        service.enregistrer(ctx, chambres[chambre_id], jour, fiches.get(chambre_id), valeurs)
    ctx.valider()
    # Tout relire : quelqu'un a pu écrire entre-temps, et le curseur renvoyé couvrirait son changement.
    ctx.db.expire_all()
    return lire_programme(jour, ctx)


@routeur.post("/affectations")
def affecter_chambres(
    jour: s.Jour, corps: s.Affectation, ctx: Annotated[Contexte, Depends(contexte(Permission.fiches_affecter))]
) -> list[s.FicheMenage]:
    voulues = set(corps.chambre_ids)
    chambres = [c for c in chambres_de(ctx) if c.id in voulues]
    if len(chambres) != len(voulues):
        raise introuvable("Chambre")
    ajouter, retirer = set(corps.ajouter), set(corps.retirer)
    if ajouter & retirer:
        raise champ_invalide("retirer", "Une même personne ne peut pas être ajoutée et retirée")
    ctx.verrouiller()
    fiches = service.charger_fiches(ctx, jour, voulues)
    if sans := [c.nom for c in chambres if c.id not in fiches]:
        raise champ_invalide("chambre_ids", f"Pas de fiche ce jour-là : {', '.join(sans)}")
    for chambre in chambres:
        actuels = {a.utilisateur_id for a in fiches[chambre.id].affectations}
        service.affecter(ctx, fiches[chambre.id], (actuels | ajouter) - retirer)
    ctx.valider()
    return service.presenter_fiches(ctx, [fiches[c.id] for c in chambres])


@routeur.get("/fiches/{chambre_id}")
def lire_fiche(jour: s.Jour, chambre_id: int, ctx: ContexteHotel) -> s.FicheMenage:
    return service.presenter_fiche(ctx, service.trouver_fiche(ctx, ctx.chambre(chambre_id), jour))


@routeur.patch("/fiches/{chambre_id}")
def modifier_fiche(jour: s.Jour, chambre_id: int, corps: s.FicheModification, ctx: ContexteHotel) -> s.FicheMenage:
    valeurs = corps.fournis()
    service.exiger_droits(ctx, valeurs)
    chambre = ctx.chambre(chambre_id)
    ctx.verrouiller()
    connue = service.charger_fiches(ctx, jour, [chambre_id]).get(chambre_id)
    fiche = service.enregistrer(ctx, chambre, jour, connue, valeurs)
    ctx.valider()
    return service.presenter_fiche(ctx, fiche)


@routeur.delete("/fiches/{chambre_id}", status_code=204)
def supprimer_fiche(
    jour: s.Jour, chambre_id: int, ctx: Annotated[Contexte, Depends(contexte(Permission.fiches_gerer))]
) -> None:
    chambre = ctx.chambre(chambre_id)
    ctx.verrouiller()
    service.supprimer(ctx, chambre, service.trouver_fiche(ctx, chambre, jour))
    ctx.valider()
