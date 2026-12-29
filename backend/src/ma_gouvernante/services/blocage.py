"""Mettre une chambre hors service et la remettre en service, à la main ou à cause d'un incident."""

from datetime import datetime

from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte
from ma_gouvernante.services.fiches import etat_chambre, lire_fiches, remettre_a_faire


def bloquer(ctx: Contexte, chambre: m.Chambre, motif: str, *, par_incident: bool, quand: datetime) -> None:
    if chambre.hors_service and par_incident:
        return  # Déjà bloquée : la première raison reste la bonne.
    nouvelle = not chambre.hors_service
    chambre.hors_service = True
    chambre.hors_service_motif = motif or None
    chambre.hors_service_par_incident = par_incident
    if nouvelle:
        chambre.hors_service_depuis = quand
    ctx.journaliser(
        m.TypeEvenement.chambre_hors_service,
        chambre_id=chambre.id,
        effectue_le=quand,
        motif=motif,
        etat=s.EtatChambre.non_pret.value,
    )


def debloquer(ctx: Contexte, chambre: m.Chambre, quand: datetime) -> None:
    if not chambre.hors_service:
        return
    chambre.hors_service = False
    chambre.hors_service_motif = None
    chambre.hors_service_depuis = None
    chambre.hors_service_par_incident = False
    fiche = lire_fiches(ctx, [chambre], ctx.aujourd_hui())[chambre.id]
    if fiche.id is not None:
        remettre_a_faire(fiche, quand)
    ctx.journaliser(
        m.TypeEvenement.chambre_en_service,
        chambre_id=chambre.id,
        effectue_le=quand,
        etat=etat_chambre(chambre, m.StatutMenage.a_faire).value,
    )


def incidents_bloquants(ctx: Contexte, chambre_id: int) -> list[m.Incident]:
    return list(
        ctx.db.exec(
            select(m.Incident).where(
                m.Incident.chambre_id == chambre_id,
                m.Incident.gravite == m.GraviteIncident.bloquant,
                m.Incident.statut.in_(m.INCIDENT_NON_CLOS),
            )
        )
    )


def journaliser_incident(ctx: Contexte, type_: m.TypeEvenement, incident: m.Incident, quand: datetime) -> None:
    ctx.journaliser(
        type_,
        chambre_id=incident.chambre_id,
        effectue_le=quand,
        incident_id=incident.id,
        emplacement=incident.emplacement,
        titre=incident.titre,
        gravite=incident.gravite.value,
        statut=incident.statut.value,
    )
