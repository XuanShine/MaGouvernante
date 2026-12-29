"""Le statut d'une fiche, avec les mêmes cas que l'interface (`frontend/tests/statut.test.ts`)."""

import json
from datetime import UTC, date, datetime, time

import pytest

from ma_gouvernante.config import Reglages
from ma_gouvernante.modeles import FicheMenage, Menage, TypeMenage, Verification
from ma_gouvernante.regles import StatutFiche, est_prete, statut_de

CAS = json.loads((Reglages().OPENAPI_PATH.parent / "cas-statut.json").read_text(encoding="utf-8"))


def _a(heure: str | None) -> datetime | None:
    return heure and datetime.combine(date(2026, 12, 24), time.fromisoformat(heure), UTC)


@pytest.mark.parametrize("cas", CAS, ids=lambda cas: cas["nom"])
def test_statut(cas: dict) -> None:
    fiche = FicheMenage(
        type=TypeMenage(cas["type"]),
        parti=cas.get("parti", False),
        ne_pas_deranger=cas.get("ne_pas_deranger", False),
        menages=[Menage(debut=_a(debut), fin=_a(fin)) for debut, fin in cas.get("menages", [])],
        verifications=[Verification(cree_le=_a(quand), pret=pret) for quand, pret in cas.get("verifications", [])],
    )
    statut = statut_de(fiche)
    assert (statut, est_prete(statut)) == (cas["statut"], cas["prete"])


def test_tous_les_statuts_sont_couverts() -> None:
    assert {cas["statut"] for cas in CAS} == set(StatutFiche)
