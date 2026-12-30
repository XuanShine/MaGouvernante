"""Règles métier pures : aucun accès à la base, aucun import de FastAPI."""

from datetime import date, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from ma_gouvernante.modeles import FicheMenage, Hotel, Pointage, RoleMembre, TypeMenage, TypePointage


class Permission(StrEnum):
    hotel_configurer = "hotel.configurer"
    equipe_gerer = "equipe.gerer"
    roles_configurer = "roles.configurer"
    cles_api_gerer = "cles_api.gerer"
    structure_gerer = "structure.gerer"
    fiches_gerer = "fiches.gerer"
    fiches_affecter = "fiches.affecter"
    fiches_cocher = "fiches.cocher"
    menages_faire = "menages.faire"
    verifications_faire = "verifications.faire"
    signalements_resoudre = "signalements.resoudre"


# Droits que la direction donne aux rôles de son choix, et le champ de l'hôtel où ce choix est gardé.
REGLABLES = {
    Permission.fiches_gerer: "roles_preparation",
    Permission.fiches_affecter: "roles_affectation",
    Permission.structure_gerer: "roles_chambres",
}

# Lire le programme, signaler et ajouter une note à un signalement sont ouverts à toute l'équipe.
_FIXES: dict[RoleMembre, frozenset[Permission]] = {
    RoleMembre.admin: frozenset(Permission) - REGLABLES.keys(),
    RoleMembre.gouvernante: frozenset(Permission)
    - REGLABLES.keys()
    - {Permission.roles_configurer, Permission.cles_api_gerer},
    RoleMembre.receptionniste: frozenset({Permission.fiches_cocher}),
    RoleMembre.femme_de_menage: frozenset({Permission.fiches_cocher, Permission.menages_faire}),
    RoleMembre.maintenance: frozenset({Permission.signalements_resoudre}),
}


def permissions_de(roles: frozenset[RoleMembre], hotel: Hotel) -> frozenset[Permission]:
    """Une personne n'a qu'un rôle ; une clé API peut en avoir plusieurs, et leurs droits s'ajoutent."""
    droits = {droit for role in roles for droit in _FIXES[role]}
    droits |= {droit for droit, champ in REGLABLES.items() if not roles.isdisjoint(getattr(hotel, champ))}
    if Permission.fiches_gerer in droits:
        # Une fiche se prépare en entier, départ du client compris.
        droits.add(Permission.fiches_cocher)
    return frozenset(droits)


ROLES_AFFECTABLES = (RoleMembre.femme_de_menage, RoleMembre.gouvernante, RoleMembre.admin)


class StatutFiche(StrEnum):
    a_faire = "a_faire"
    en_cours = "en_cours"
    faite = "faite"
    verifiee = "verifiee"
    a_refaire = "a_refaire"
    ne_pas_deranger = "ne_pas_deranger"
    rien_a_faire = "rien_a_faire"


def statut_de(fiche: FicheMenage) -> StatutFiche:
    """L'interface applique la même règle hors-ligne : `api/cas-statut.json` vérifie les deux."""
    if any(menage.fin is None for menage in fiche.menages):
        return StatutFiche.en_cours
    derniere = max(fiche.verifications, key=lambda v: v.cree_le, default=None)
    # Une vérification vaut pour tous les ménages commencés avant elle. Comparer aux débuts plutôt qu'aux
    # fins évite qu'un « à refaire » se perde parce que deux téléphones n'ont pas tout à fait la même heure.
    if derniere and all(menage.debut <= derniere.cree_le for menage in fiche.menages):
        return StatutFiche.verifiee if derniere.pret else StatutFiche.a_refaire
    if fiche.menages:
        return StatutFiche.faite
    if fiche.ne_pas_deranger:
        return StatutFiche.ne_pas_deranger
    if fiche.type == TypeMenage.ne_pas_faire:
        return StatutFiche.rien_a_faire
    return StatutFiche.a_faire


def est_prete(statut: StatutFiche) -> bool | None:
    """La réception peut-elle donner la chambre ? Nul quand la fiche n'en dit rien."""
    if statut == StatutFiche.rien_a_faire:
        return None
    return statut in (StatutFiche.faite, StatutFiche.verifiee)


def pointe_aujourd_hui(dernier: Pointage | None, type_: TypePointage, fuseau: str) -> bool:
    """Le dernier pointage est de ce type, et du jour : une arrivée d'hier ne compte plus."""
    if dernier is None or dernier.type != type_:
        return False
    return dernier.instant.astimezone(ZoneInfo(fuseau)).date() == jour_courant(fuseau)


def jour_courant(fuseau: str) -> date:
    return datetime.now(ZoneInfo(fuseau)).date()
