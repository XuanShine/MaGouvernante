"""Règles métier pures : aucun accès à la base, aucun import de FastAPI."""

from datetime import date, datetime
from enum import StrEnum
from typing import NamedTuple
from zoneinfo import ZoneInfo

from ma_gouvernante.modeles import RoleMembre, StatutMenage


class RoleAcces(StrEnum):
    admin = "admin"
    gouvernante = "gouvernante"
    femme_de_menage = "femme_de_menage"
    maintenance = "maintenance"
    pms = "pms"


class Permission(StrEnum):
    hotel_configurer = "hotel.configurer"
    equipe_gerer = "equipe.gerer"
    cles_api_gerer = "cles_api.gerer"
    structure_gerer = "structure.gerer"
    pastilles_gerer = "pastilles.gerer"
    programme_gerer = "programme.gerer"
    chambres_bloquer = "chambres.bloquer"
    chambres_debloquer = "chambres.debloquer"
    incidents_traiter = "incidents.traiter"
    client_voir = "client.voir"


_ENCADREMENT = frozenset(Permission) - {Permission.cles_api_gerer}

_PERMISSIONS: dict[RoleAcces, frozenset[Permission]] = {
    RoleAcces.admin: frozenset(Permission),
    RoleAcces.gouvernante: _ENCADREMENT,
    RoleAcces.femme_de_menage: frozenset(),
    RoleAcces.maintenance: frozenset({Permission.incidents_traiter, Permission.chambres_debloquer}),
    RoleAcces.pms: frozenset(
        {
            Permission.structure_gerer,
            Permission.programme_gerer,
            Permission.chambres_bloquer,
            Permission.chambres_debloquer,
            Permission.client_voir,
        }
    ),
}

ROLES_AFFECTABLES = (RoleMembre.femme_de_menage, RoleMembre.gouvernante, RoleMembre.admin)


def permissions_du_role(role: RoleAcces, *, afficher_nom_client: bool) -> frozenset[Permission]:
    permissions = _PERMISSIONS[role]
    return permissions | {Permission.client_voir} if afficher_nom_client else permissions


class Etapes(NamedTuple):
    principale: StatutMenage | None
    autres: tuple[StatutMenage, ...]

    @property
    def toutes(self) -> tuple[StatutMenage, ...]:
        return (self.principale, *self.autres) if self.principale else self.autres


_S = StatutMenage
_AUCUNE = Etapes(None, ())

_PRINCIPALE_ENCADREMENT = {
    _S.a_faire: _S.en_cours,
    _S.en_cours: _S.prete,
    _S.a_controler: _S.prete,
    _S.prete: _S.a_faire,
    _S.ne_pas_deranger: _S.a_faire,
    _S.refus_recouche: _S.a_faire,
}


def etapes_suivantes(role: RoleAcces, statut: StatutMenage, *, controle_obligatoire: bool) -> Etapes:
    if role in (RoleAcces.admin, RoleAcces.gouvernante, RoleAcces.pms):
        principale = _PRINCIPALE_ENCADREMENT[statut]
        return Etapes(principale, tuple(s for s in _S if s not in (statut, principale)))

    if role == RoleAcces.femme_de_menage:
        match statut:
            case _S.a_faire:
                return Etapes(_S.en_cours, (_S.ne_pas_deranger, _S.refus_recouche))
            case _S.en_cours if controle_obligatoire:
                return Etapes(_S.a_controler, (_S.a_faire, _S.ne_pas_deranger, _S.refus_recouche))
            case _S.en_cours:
                return Etapes(_S.prete, (_S.a_controler, _S.a_faire, _S.ne_pas_deranger, _S.refus_recouche))
            case _S.ne_pas_deranger:
                return Etapes(_S.en_cours, (_S.refus_recouche, _S.a_faire))
            case _S.refus_recouche:
                return Etapes(_S.en_cours, (_S.a_faire,))

    return _AUCUNE


def jour_courant(fuseau: str) -> date:
    return datetime.now(ZoneInfo(fuseau)).date()
