import re
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, ContexteHotel, contexte
from ma_gouvernante.db import maintenant
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide
from ma_gouvernante.services.blocage import bloquer, debloquer, incidents_bloquants, journaliser_incident
from ma_gouvernante.workflow import Permission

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


def _valider_structure(ctx: Contexte, conflit: str, **donnees) -> None:
    ctx.journaliser(m.TypeEvenement.structure_modifiee, **donnees)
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
    ctx.journaliser(m.TypeEvenement.structure_modifiee)
    ctx.valider()


# ── Chambres ──


@routeur.get("/chambres")
def lister_chambres(ctx: ContexteHotel, archivees: bool = False) -> list[s.Chambre]:
    return [s.Chambre.model_validate(c) for c in chambres_de(ctx, archivees=archivees)]


@routeur.post("/chambres", status_code=201)
def creer_chambre(corps: s.ChambreCreation, ctx: ContexteStructure) -> s.Chambre:
    ctx.verifier_etage(corps.etage_id)
    chambre = m.Chambre(hotel_id=ctx.hotel.id, **_nettoyer_equipements(corps.model_dump()))
    ctx.db.add(chambre)
    _valider_structure(ctx, f"Une chambre « {corps.nom} » ou cette référence existe déjà")
    return s.Chambre.model_validate(chambre)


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
        chambre = par_reference.get(voulue.reference_externe) or sans_reference.pop(voulue.nom, None)
        if chambre is None:
            chambre = m.Chambre(hotel_id=ctx.hotel.id, etage_id=etages[voulue.etage].id, nom=voulue.nom)
            ctx.db.add(chambre)
        chambre.reference_externe = voulue.reference_externe
        chambre.nom = voulue.nom
        chambre.etage_id = etages[voulue.etage].id
        chambre.ordre = voulue.ordre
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
    archivee = valeurs.pop("archivee", chambre.archivee)
    if archivee != chambre.archivee:
        chambre.archivee_le = maintenant() if archivee else None
    chambre.sqlmodel_update(valeurs)
    nom = chambre.nom
    _valider_structure(ctx, f"Une chambre « {nom} » ou cette référence existe déjà", chambre_id=chambre_id)
    return s.Chambre.model_validate(chambre)


@routeur.put("/chambres/{chambre_id}/hors-service")
def mettre_hors_service(
    chambre_id: int, corps: s.HorsService, ctx: Annotated[Contexte, Depends(contexte(Permission.chambres_bloquer))]
) -> s.Chambre:
    chambre = ctx.chambre(chambre_id)
    bloquer(ctx, chambre, corps.motif, par_incident=False, quand=maintenant())
    ctx.valider()
    return s.Chambre.model_validate(chambre)


@routeur.delete("/chambres/{chambre_id}/hors-service")
def remettre_en_service(
    chambre_id: int, ctx: Annotated[Contexte, Depends(contexte(Permission.chambres_debloquer))]
) -> s.Chambre:
    chambre = ctx.chambre(chambre_id)
    quand = maintenant()
    for incident in incidents_bloquants(ctx, chambre_id):
        incident.gravite = m.GraviteIncident.majeur
        journaliser_incident(ctx, m.TypeEvenement.incident_modifie, incident, quand)
    debloquer(ctx, chambre, quand)
    ctx.valider()
    return s.Chambre.model_validate(chambre)
