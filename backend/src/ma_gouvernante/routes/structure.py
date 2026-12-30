import re
from collections.abc import Iterable
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, ContexteHotel, contexte
from ma_gouvernante.db import maintenant
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide
from ma_gouvernante.regles import Permission

routeur = APIRouter(prefix="/hotels/{hotel_id}", tags=["Structure"])
ContexteStructure = Annotated[Contexte, Depends(contexte(Permission.structure_gerer))]


def etages_de(ctx: Contexte) -> list[m.Etage]:
    return list(ctx.db.exec(select(m.Etage).where(m.Etage.hotel_id == ctx.hotel.id).order_by(m.Etage.numero)))


def _naturel(nom: str) -> list[str | int]:
    """« 2 » avant « 10 ». Le découpage alterne toujours texte et nombre : les listes restent comparables."""
    return [int(morceau) if rang % 2 else morceau for rang, morceau in enumerate(re.split(r"(\d+)", nom))]


def chambres_de(ctx: Contexte, *, archivees: bool = False) -> list[m.Chambre]:
    """Dans l'ordre d'un parcours : par étage, puis ordre choisi, puis numéro."""
    requete = select(m.Chambre, m.Etage.numero).join(m.Etage, m.Etage.id == m.Chambre.etage_id)
    requete = requete.where(m.Chambre.hotel_id == ctx.hotel.id)
    if not archivees:
        requete = requete.where(m.Chambre.archivee_le.is_(None))
    lignes = sorted(ctx.db.exec(requete), key=lambda ligne: (ligne[1], ligne[0].ordre, _naturel(ligne[0].nom)))
    return [chambre for chambre, _numero in lignes]


def _a_la_suite(chambres: Iterable[m.Chambre], etage_id: int) -> int:
    """L'ordre d'une chambre qui arrive à un étage : à la fin s'il a été rangé, sinon à sa place par numéro."""
    ordres = {c.ordre for c in chambres if c.etage_id == etage_id}
    return max(ordres) + 1 if len(ordres) > 1 else next(iter(ordres), 0)


def _valider_structure(ctx: Contexte, conflit: str, **donnees) -> None:
    ctx.journaliser(m.ActionHistorique.structure_modifiee, **donnees)
    try:
        ctx.valider()
    except IntegrityError as erreur:
        raise Erreur(CodeErreur.doublon, conflit) from erreur


def _nettoyer_equipements(valeurs: dict) -> dict:
    if "equipements" in valeurs:
        valeurs["equipements"] = [e.strip() for e in valeurs["equipements"] if e.strip()]
    return valeurs


# ── Étages ──


@routeur.get("/etages")
def lister_etages(ctx: ContexteHotel) -> list[s.Etage]:
    return [s.Etage.model_validate(e) for e in etages_de(ctx)]


@routeur.post("/etages", status_code=201)
def creer_etage(corps: s.EtageCreation, ctx: ContexteStructure) -> s.Etage:
    etage = m.Etage(hotel_id=ctx.hotel.id, **corps.model_dump())
    ctx.db.add(etage)
    _valider_structure(ctx, f"L'étage {corps.numero} existe déjà")
    return s.Etage.model_validate(etage)


@routeur.patch("/etages/{etage_id}")
def modifier_etage(etage_id: int, corps: s.EtageModification, ctx: ContexteStructure) -> s.Etage:
    etage = ctx.trouver(m.Etage, etage_id, "Étage")
    etage.sqlmodel_update(corps.fournis())
    _valider_structure(ctx, f"L'étage {corps.numero} existe déjà")
    return s.Etage.model_validate(etage)


@routeur.delete("/etages/{etage_id}", status_code=204)
def supprimer_etage(etage_id: int, ctx: ContexteStructure) -> None:
    etage = ctx.trouver(m.Etage, etage_id, "Étage")
    if ctx.db.exec(select(m.Chambre.id).where(m.Chambre.etage_id == etage_id).limit(1)).first() is not None:
        raise Erreur(CodeErreur.etage_non_vide, "Des chambres, peut-être archivées, sont encore à cet étage")
    ctx.db.delete(etage)
    ctx.journaliser(m.ActionHistorique.structure_modifiee)
    ctx.valider()


@routeur.put("/etages/{etage_id}/ordre")
def ranger_chambres(etage_id: int, corps: s.ChambresRangement, ctx: ContexteStructure) -> list[s.Chambre]:
    ctx.verrouiller()
    ctx.trouver(m.Etage, etage_id, "Étage")
    restantes = {c.id: c for c in chambres_de(ctx, archivees=True) if c.etage_id == etage_id}
    if len(set(corps.chambres)) != len(corps.chambres):
        raise champ_invalide("chambres", "Une même chambre apparaît plusieurs fois")
    if not restantes.keys() >= set(corps.chambres):
        raise champ_invalide("chambres", "Une de ces chambres n'est pas à cet étage")

    rangees = [restantes.pop(chambre_id) for chambre_id in corps.chambres] + list(restantes.values())
    for ordre, chambre in enumerate(rangees, start=1):
        chambre.ordre = ordre
    if any(ctx.db.is_modified(c) for c in rangees):
        ctx.journaliser(m.ActionHistorique.structure_modifiee)
    ctx.valider()
    return [s.Chambre.model_validate(c) for c in rangees if not c.archivee]


# ── Chambres ──


@routeur.get("/chambres")
def lister_chambres(ctx: ContexteHotel, archivees: bool = False) -> list[s.Chambre]:
    return [s.Chambre.model_validate(c) for c in chambres_de(ctx, archivees=archivees)]


@routeur.post("/chambres", status_code=201)
def creer_chambre(corps: s.ChambreCreation, ctx: ContexteStructure) -> s.Chambre:
    ctx.verifier_etage(corps.etage_id)
    valeurs = _nettoyer_equipements(corps.fournis())
    if "ordre" not in valeurs:
        valeurs["ordre"] = _a_la_suite(chambres_de(ctx, archivees=True), corps.etage_id)
    chambre = m.Chambre(hotel_id=ctx.hotel.id, **valeurs)
    ctx.db.add(chambre)
    _valider_structure(ctx, f"Une chambre « {corps.nom} » ou cette référence existe déjà")
    return s.Chambre.model_validate(chambre)


@routeur.post("/chambres/lot", status_code=201)
def creer_chambres(corps: s.ChambresCreation, ctx: ContexteStructure) -> list[s.Chambre]:
    ctx.verrouiller()
    ctx.verifier_etage(corps.etage_id)
    if len(set(corps.noms)) != len(corps.noms):
        raise champ_invalide("noms", "Un même numéro apparaît plusieurs fois")
    connues = chambres_de(ctx, archivees=True)
    if prises := sorted({c.nom for c in connues if not c.archivee} & set(corps.noms), key=_naturel):
        raise Erreur(CodeErreur.doublon, f"Déjà dans l'hôtel : {', '.join(prises)}. Aucune chambre n'a été créée")

    commun = _nettoyer_equipements(corps.model_dump(exclude={"noms"}))
    creees = []
    for nom in corps.noms:
        chambre = m.Chambre(hotel_id=ctx.hotel.id, nom=nom, ordre=_a_la_suite(connues, corps.etage_id), **commun)
        connues.append(chambre)
        creees.append(chambre)
    ctx.db.add_all(creees)
    _valider_structure(ctx, "Une de ces chambres existe déjà")
    return [s.Chambre.model_validate(c) for c in creees]


@routeur.put("/chambres")
def synchroniser_chambres(corps: s.ChambresSynchronisation, ctx: ContexteStructure) -> list[s.Chambre]:
    references = [c.reference_externe for c in corps.chambres]
    if len(set(references)) != len(references):
        raise champ_invalide("chambres", "Une même référence externe apparaît plusieurs fois")

    etages = {e.numero: e for e in etages_de(ctx)}
    for numero in sorted({c.etage for c in corps.chambres} - etages.keys()):
        etages[numero] = m.Etage(
            hotel_id=ctx.hotel.id, numero=numero, libelle="Rez-de-chaussée" if numero == 0 else f"Étage {numero}"
        )
        ctx.db.add(etages[numero])
    ctx.db.flush()

    connues = chambres_de(ctx, archivees=True)
    par_reference = {c.reference_externe: c for c in connues if c.reference_externe}
    sans_reference = {c.nom: c for c in connues if not c.reference_externe and not c.archivee}

    for voulue in corps.chambres:
        etage_id = etages[voulue.etage].id
        chambre = par_reference.get(voulue.reference_externe) or sans_reference.pop(voulue.nom, None)
        if voulue.ordre is not None:
            ordre = voulue.ordre
        elif chambre is not None and chambre.etage_id == etage_id:
            ordre = chambre.ordre
        else:
            ordre = _a_la_suite(connues, etage_id)
        if chambre is None:
            chambre = m.Chambre(hotel_id=ctx.hotel.id, etage_id=etage_id, nom=voulue.nom)
            ctx.db.add(chambre)
            connues.append(chambre)
        chambre.reference_externe = voulue.reference_externe
        chambre.nom = voulue.nom
        chambre.etage_id = etage_id
        chambre.ordre = ordre
        if voulue.type is not None:
            chambre.type = voulue.type
        chambre.archivee_le = None

    if corps.archiver_absentes:
        for reference, chambre in par_reference.items():
            if reference not in references and not chambre.archivee:
                chambre.archivee_le = maintenant()

    # Un PMS renvoie souvent la même liste : ne réveiller les écrans que si quelque chose a bougé.
    if ctx.db.new or any(ctx.db.is_modified(objet) for objet in ctx.db.dirty):
        _valider_structure(ctx, "Deux chambres porteraient le même nom")
    return [s.Chambre.model_validate(c) for c in chambres_de(ctx)]


@routeur.get("/chambres/{chambre_id}")
def lire_chambre(chambre_id: int, ctx: ContexteHotel) -> s.Chambre:
    return s.Chambre.model_validate(ctx.trouver(m.Chambre, chambre_id, "Chambre"))


@routeur.patch("/chambres/{chambre_id}")
def modifier_chambre(chambre_id: int, corps: s.ChambreModification, ctx: ContexteStructure) -> s.Chambre:
    chambre = ctx.trouver(m.Chambre, chambre_id, "Chambre")
    valeurs = _nettoyer_equipements(corps.fournis())
    if "etage_id" in valeurs:
        ctx.verifier_etage(valeurs["etage_id"])
        if valeurs["etage_id"] != chambre.etage_id and "ordre" not in valeurs:
            valeurs["ordre"] = _a_la_suite(chambres_de(ctx, archivees=True), valeurs["etage_id"])
    archivee = valeurs.pop("archivee", chambre.archivee)
    if archivee != chambre.archivee:
        chambre.archivee_le = maintenant() if archivee else None
    chambre.sqlmodel_update(valeurs)
    nom = chambre.nom
    _valider_structure(ctx, f"Une chambre « {nom} » ou cette référence existe déjà", chambre_id=chambre_id)
    return s.Chambre.model_validate(chambre)
