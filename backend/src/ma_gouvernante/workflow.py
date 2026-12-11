from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ma_gouvernante.models import Hotel, RoleHotel, StatutMenage


def transitions_autorisees(
    role: RoleHotel,
    statut_actuel: StatutMenage,
    controle_obligatoire: bool,
) -> list[StatutMenage]:
    if role == RoleHotel.femme_de_menage:
        if statut_actuel == StatutMenage.a_faire:
            return [
                StatutMenage.en_cours,
                StatutMenage.ne_pas_deranger,
                StatutMenage.refus_recouche,
            ]
        if statut_actuel == StatutMenage.en_cours:
            cible_fin = StatutMenage.a_controler if controle_obligatoire else StatutMenage.prete
            options = [
                cible_fin,
                StatutMenage.a_faire,
                StatutMenage.ne_pas_deranger,
                StatutMenage.refus_recouche,
            ]
            if not controle_obligatoire:
                options.insert(1, StatutMenage.a_controler)
            return options
        if statut_actuel == StatutMenage.ne_pas_deranger:
            return [
                StatutMenage.en_cours,
                StatutMenage.refus_recouche,
                StatutMenage.a_faire,
            ]
        if statut_actuel == StatutMenage.refus_recouche:
            return [StatutMenage.a_faire, StatutMenage.en_cours]
        return []

    if role in (RoleHotel.gouvernante, RoleHotel.admin):
        ordre = [
            StatutMenage.prete,
            StatutMenage.a_controler,
            StatutMenage.en_cours,
            StatutMenage.a_faire,
            StatutMenage.ne_pas_deranger,
            StatutMenage.refus_recouche,
            StatutMenage.hors_service,
        ]
        return [s for s in ordre if s != statut_actuel]

    if role == RoleHotel.maintenance:
        if statut_actuel == StatutMenage.hors_service:
            return [StatutMenage.a_faire]
        return []

    return []


def action_principale(
    role: RoleHotel,
    statut_actuel: StatutMenage,
    controle_obligatoire: bool,
) -> dict[str, str] | None:
    if role == RoleHotel.femme_de_menage:
        if statut_actuel in (StatutMenage.a_faire, StatutMenage.ne_pas_deranger, StatutMenage.refus_recouche):
            return {
                "cible": StatutMenage.en_cours.value,
                "libelle": "Démarrer le ménage",
                "variante": "primary",
            }
        if statut_actuel == StatutMenage.en_cours:
            if controle_obligatoire:
                return {
                    "cible": StatutMenage.a_controler.value,
                    "libelle": "Terminer (à contrôler)",
                    "variante": "warning",
                }
            return {
                "cible": StatutMenage.prete.value,
                "libelle": "Terminer (Prête)",
                "variante": "success",
            }
        return None

    if role in (RoleHotel.gouvernante, RoleHotel.admin):
        if statut_actuel == StatutMenage.a_faire:
            return {
                "cible": StatutMenage.en_cours.value,
                "libelle": "Démarrer le ménage",
                "variante": "primary",
            }
        if statut_actuel in (StatutMenage.en_cours, StatutMenage.a_controler):
            return {
                "cible": StatutMenage.prete.value,
                "libelle": "Valider Prête",
                "variante": "success",
            }
        if statut_actuel == StatutMenage.prete:
            return {
                "cible": StatutMenage.a_faire.value,
                "libelle": "Repasser À faire",
                "variante": "secondary",
            }
        if statut_actuel == StatutMenage.hors_service:
            return {
                "cible": StatutMenage.a_faire.value,
                "libelle": "Remettre en service",
                "variante": "secondary",
            }
        return {
            "cible": StatutMenage.a_faire.value,
            "libelle": "Remettre À faire",
            "variante": "secondary",
        }

    if role == RoleHotel.maintenance and statut_actuel == StatutMenage.hors_service:
        return {
            "cible": StatutMenage.a_faire.value,
            "libelle": "Remettre en service",
            "variante": "success",
        }

    return None


def etat_pms_depuis_statut(statut: StatutMenage) -> Literal["pret", "non_pret"]:
    return "pret" if statut == StatutMenage.prete else "non_pret"


def date_jour_hotel(hotel: Hotel) -> date:
    try:
        tz = ZoneInfo(hotel.fuseau_horaire)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("Europe/Paris")
    return datetime.now(tz).date()
