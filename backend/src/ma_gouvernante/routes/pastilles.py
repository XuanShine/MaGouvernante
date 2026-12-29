from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.contexte import ActeurCourant, Contexte, ContexteHotel, contexte, moment_reel, role_dans_hotel
from ma_gouvernante.db import SessionDb, maintenant
from ma_gouvernante.erreurs import Erreur, introuvable
from ma_gouvernante.idempotence import Rejouable
from ma_gouvernante.securite import nouveau_jeton_pastille
from ma_gouvernante.services.fiches import verrouiller_fiches
from ma_gouvernante.workflow import Permission

routeur = APIRouter(tags=["Pastilles"])
ContextePastilles = Annotated[Contexte, Depends(contexte(Permission.pastilles_gerer))]


def _presenter(pastille: m.Pastille) -> s.Pastille:
    adresse = lire_reglages().PUBLIC_BASE_URL.rstrip("/")
    return s.Pastille(**pastille.model_dump(), url=f"{adresse}/t/{pastille.jeton}")


@routeur.get("/hotels/{hotel_id}/pastilles")
def lister_pastilles(ctx: ContexteHotel) -> list[s.Pastille]:
    pastilles = ctx.db.exec(
        select(m.Pastille)
        .join(m.Chambre, m.Chambre.id == m.Pastille.chambre_id)
        .where(m.Pastille.hotel_id == ctx.hotel.id, m.Pastille.revoquee_le.is_(None), m.Chambre.archivee_le.is_(None))
        .order_by(m.Chambre.nom, m.Pastille.id)
    )
    return [_presenter(p) for p in pastilles]


@routeur.post("/hotels/{hotel_id}/pastilles", status_code=201)
def creer_pastille(corps: s.PastilleCreation, ctx: ContextePastilles) -> s.Pastille:
    ctx.chambre(corps.chambre_id)
    pastille = m.Pastille(hotel_id=ctx.hotel.id, jeton=nouveau_jeton_pastille(), **corps.model_dump())
    ctx.db.add(pastille)
    ctx.valider()
    return _presenter(pastille)


@routeur.delete("/hotels/{hotel_id}/pastilles/{pastille_id}", status_code=204)
def revoquer_pastille(pastille_id: int, ctx: ContextePastilles) -> None:
    pastille = ctx.trouver(m.Pastille, pastille_id, "Pastille")
    if pastille.revoquee_le is not None:
        raise introuvable("Pastille")
    pastille.revoquee_le = maintenant()
    ctx.valider()


@routeur.post("/scans", status_code=201)
def scanner_pastille(corps: s.ScanDemande, db: SessionDb, acteur: ActeurCourant, rejouable: Rejouable) -> s.Scan:
    if connue := rejouable.reponse_connue(corps):
        return connue
    pastille = db.exec(
        select(m.Pastille).where(m.Pastille.jeton == corps.jeton, m.Pastille.revoquee_le.is_(None))
    ).first()
    if pastille is None:
        raise introuvable("Pastille")
    try:
        hotel, role = role_dans_hotel(db, acteur, pastille.hotel_id)
    except Erreur as erreur:
        # Même réponse que pour un jeton inventé : rien ne révèle qu'il sert dans un autre hôtel.
        raise introuvable("Pastille") from erreur

    ctx = Contexte(db=db, acteur=acteur, hotel=hotel, role=role)
    chambre = ctx.chambre(pastille.chambre_id)
    quand = moment_reel(corps.effectue_le)
    jour = ctx.aujourd_hui()
    verrouiller_fiches(ctx, [chambre], jour)[chambre.id].dernier_scan_le = quand
    pastille.dernier_scan_le = quand
    ctx.journaliser(
        m.TypeEvenement.chambre_scannee,
        chambre_id=chambre.id,
        jour=jour,
        effectue_le=quand,
        emplacement=pastille.emplacement,
    )
    scan = s.Scan(hotel_id=hotel.id, chambre_id=chambre.id, chambre_nom=chambre.nom, jour=jour)
    rejouable.retenir(scan, 201)
    ctx.valider()
    return scan
