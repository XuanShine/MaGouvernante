from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, ContexteHotel, contexte, moment_reel
from ma_gouvernante.erreurs import champ_invalide, introuvable
from ma_gouvernante.idempotence import Rejouable
from ma_gouvernante.routes.structure import chambres_de, etages_de
from ma_gouvernante.services import fiches as service
from ma_gouvernante.services.journal import dernier_curseur
from ma_gouvernante.workflow import ROLES_AFFECTABLES, Permission, RoleAcces

routeur = APIRouter(prefix="/hotels/{hotel_id}/programmes/{jour}", tags=["Programme"])
ContexteProgramme = Annotated[Contexte, Depends(contexte(Permission.programme_gerer))]


def _source(ctx: Contexte) -> m.SourceProgramme:
    return m.SourceProgramme.pms if ctx.role == RoleAcces.pms else m.SourceProgramme.manuel


@routeur.get("")
def lire_programme(jour: s.Jour, ctx: ContexteHotel) -> s.Programme:
    # Le curseur d'abord : un changement concurrent sera relu une fois de trop, jamais oublié.
    curseur = dernier_curseur(ctx)
    chambres = chambres_de(ctx)
    affectables = ctx.db.exec(
        select(m.Utilisateur.id, m.Utilisateur.nom, m.Membre.role)
        .join(m.Membre, m.Membre.utilisateur_id == m.Utilisateur.id)
        .where(m.Membre.hotel_id == ctx.hotel.id, m.Membre.actif.is_(True), m.Membre.role.in_(ROLES_AFFECTABLES))
        .order_by(m.Utilisateur.nom)
    )
    return s.Programme(
        hotel_id=ctx.hotel.id,
        jour=jour,
        curseur=curseur,
        etages=[s.Etage.model_validate(e) for e in etages_de(ctx)],
        chambres=[s.Chambre.model_validate(c) for c in chambres],
        fiches=service.presenter_fiches(ctx, chambres, service.lire_fiches(ctx, chambres, jour)),
        affectables=[s.Affectable(utilisateur_id=i, nom=nom, role=role) for i, nom, role in affectables],
    )


@routeur.put("")
def remplacer_programme(jour: s.Jour, corps: s.ProgrammeRemplacement, ctx: ContexteProgramme) -> s.Programme:
    service.verifier_programme_modifiable(ctx)
    voulues = {f.chambre_id: f.model_dump(exclude={"chambre_id"}) for f in corps.fiches}
    if len(voulues) != len(corps.fiches):
        raise champ_invalide("fiches", "Une même chambre apparaît plusieurs fois")
    chambres = chambres_de(ctx)
    if inconnues := voulues.keys() - {c.id for c in chambres}:
        raise champ_invalide("fiches", f"Chambres inconnues : {', '.join(map(str, sorted(inconnues)))}")

    vide = s.FicheProgramme(chambre_id=0, categorie=m.CategorieMenage.libre).model_dump(exclude={"chambre_id"})
    modifiees = 0
    for chambre_id, fiche in service.verrouiller_fiches(ctx, chambres, jour).items():
        if service.appliquer_programme(fiche, voulues.get(chambre_id, vide), _source(ctx)):
            modifiees += 1

    if ctx.role == RoleAcces.pms and not ctx.hotel.programme_pilote:
        ctx.hotel.programme_pilote = True
        ctx.journaliser(m.TypeEvenement.hotel_modifie, champs=["programme_pilote"])
    if modifiees:
        ctx.journaliser(m.TypeEvenement.programme_remplace, jour=jour, fiches_modifiees=modifiees)
    ctx.valider()
    return lire_programme(jour, ctx)


@routeur.post("/affectations")
def affecter_chambres(jour: s.Jour, corps: s.Affectation, ctx: ContexteProgramme) -> list[s.Fiche]:
    voulues = set(corps.chambre_ids)
    chambres = [c for c in chambres_de(ctx) if c.id in voulues]
    if len(chambres) != len(voulues):
        raise introuvable("Chambre")
    personne = None if corps.affectee_a_id is None else service.trouver_affectable(ctx, corps.affectee_a_id)
    fiches = service.verrouiller_fiches(ctx, chambres, jour)
    for chambre in chambres:
        service.affecter(ctx, fiches[chambre.id], personne)
    ctx.valider()
    return service.presenter_fiches(ctx, chambres, fiches)


@routeur.get("/fiches/{chambre_id}")
def lire_fiche(jour: s.Jour, chambre_id: int, ctx: ContexteHotel) -> s.Fiche:
    chambre = ctx.chambre(chambre_id)
    return service.presenter_fiche(ctx, chambre, service.lire_fiches(ctx, [chambre], jour)[chambre_id])


@routeur.patch("/fiches/{chambre_id}")
def modifier_fiche(jour: s.Jour, chambre_id: int, corps: s.FicheModification, ctx: ContexteHotel) -> s.Fiche:
    valeurs = corps.fournis()
    programme = {champ: valeurs[champ] for champ in service.CHAMPS_PROGRAMME if champ in valeurs}
    if valeurs.keys() - {"note"}:
        ctx.exiger(Permission.programme_gerer)
    if programme:
        service.verifier_programme_modifiable(ctx)
    chambre = ctx.chambre(chambre_id)
    affecte = "affectee_a_id" in valeurs
    personne = service.trouver_affectable(ctx, corps.affectee_a_id) if affecte and corps.affectee_a_id else None

    fiche = service.verrouiller_fiches(ctx, [chambre], jour)[chambre_id]
    changes = service.appliquer_programme(fiche, programme, _source(ctx))
    if "note" in valeurs and corps.note != fiche.note:
        fiche.note = corps.note
        changes.append("note")
    if changes:
        ctx.journaliser(m.TypeEvenement.fiche_modifiee, chambre_id=chambre_id, jour=jour, champs=changes)
    if affecte:
        service.affecter(ctx, fiche, personne)
    ctx.valider()
    return service.presenter_fiche(ctx, chambre, fiche)


@routeur.post("/fiches/{chambre_id}/transitions")
def changer_statut(
    jour: s.Jour, chambre_id: int, corps: s.Transition, ctx: ContexteHotel, rejouable: Rejouable
) -> s.Fiche:
    if connue := rejouable.reponse_connue(corps):
        return connue
    chambre = ctx.chambre(chambre_id)
    via_pastille = (
        corps.jeton_pastille is not None
        and ctx.db.exec(
            select(m.Pastille.id).where(
                m.Pastille.jeton == corps.jeton_pastille,
                m.Pastille.chambre_id == chambre_id,
                m.Pastille.revoquee_le.is_(None),
            )
        ).first()
        is not None
    )
    fiche = service.verrouiller_fiches(ctx, [chambre], jour)[chambre_id]
    quand = moment_reel(corps.effectue_le)
    service.changer_statut(ctx, chambre, fiche, corps, via_pastille=via_pastille, quand=quand)
    reponse = service.presenter_fiche(ctx, chambre, fiche)
    rejouable.retenir(reponse, 200)
    ctx.valider()
    return reponse
