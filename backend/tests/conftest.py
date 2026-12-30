"""Les tests passent par l'API, comme n'importe quel client.

Par défaut sur SQLite. Pour PostgreSQL :
    TEST_DATABASE_URL=postgresql+psycopg://postgres:test@localhost:55432/postgres uv run pytest
La base indiquée est vidée à chaque test.
"""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from ma_gouvernante import modeles as m
from ma_gouvernante import securite
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.db import moteur, nouvelle_session
from ma_gouvernante.main import PREFIXE, creer_app
from ma_gouvernante.modeles import RoleMembre

MOT_DE_PASSE = "motdepasse"
JOUR = "2026-12-24"  # Un jour passé : on ne fait pas le ménage à l'avance.

# Argon2 est lent exprès ; les tests n'ont pas besoin de cette protection.
securite._argon2 = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
_HASH = securite.hacher_mot_de_passe(MOT_DE_PASSE)


@pytest.fixture(autouse=True)
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("DATABASE_URL", os.environ.get("TEST_DATABASE_URL", f"sqlite:///{tmp_path}/test.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("FRONTEND_DIST_DIR", str(tmp_path / "dist"))
    lire_reglages.cache_clear()
    moteur.cache_clear()
    monkeypatch.setattr(securite.frein_connexion, "_echecs", type(securite.frein_connexion._echecs)(list))
    SQLModel.metadata.drop_all(moteur())
    SQLModel.metadata.create_all(moteur())
    yield
    moteur().dispose()
    lire_reglages.cache_clear()
    moteur.cache_clear()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(creer_app(), base_url="http://testserver" + PREFIXE) as tc:
        yield tc


@dataclass
class Appelant:
    """Un client de l'API muni d'un jeton, et placé dans un hôtel."""

    client: TestClient
    jeton: str
    hotel_id: int

    def appeler(
        self, methode: str, chemin: str, *, attendu: int | None = None, cle: str | None = None, **options
    ) -> Any:
        """`chemin` est relatif à l'hôtel, sauf s'il commence par `/`."""
        entetes = {"Authorization": f"Bearer {self.jeton}"} | ({"Idempotency-Key": cle} if cle else {})
        adresse = chemin if chemin.startswith("/") else f"/hotels/{self.hotel_id}/{chemin}".rstrip("/")
        reponse = self.client.request(methode, adresse, headers=entetes, **options)
        if attendu is not None:
            assert reponse.status_code == attendu, reponse.text
        elif reponse.is_error:
            raise AssertionError(f"{methode} {adresse} → {reponse.status_code} {reponse.text}")
        return reponse.json() if reponse.content and "json" in reponse.headers["content-type"] else reponse

    def get(self, chemin: str, **o) -> Any:
        return self.appeler("GET", chemin, **o)

    def post(self, chemin: str, corps: dict | None = None, **o) -> Any:
        return self.appeler("POST", chemin, json=corps, **o)

    def put(self, chemin: str, corps: dict | None = None, **o) -> Any:
        return self.appeler("PUT", chemin, json=corps, **o)

    def patch(self, chemin: str, corps: dict, **o) -> Any:
        return self.appeler("PATCH", chemin, json=corps, **o)

    def delete(self, chemin: str, **o) -> Any:
        return self.appeler("DELETE", chemin, **o)

    def fiche(self, chambre_id: int, jour: str = JOUR, **o) -> Any:
        return self.get(f"programmes/{jour}/fiches/{chambre_id}", **o)

    def preparer(self, chambre_id: int, *, jour: str = JOUR, attendu=None, **champs) -> Any:
        return self.patch(f"programmes/{jour}/fiches/{chambre_id}", champs, attendu=attendu)

    def commencer(self, chambre_id: int, *, jour: str = JOUR, cle=None, attendu=None, **corps) -> Any:
        return self.post(f"programmes/{jour}/fiches/{chambre_id}/menages", corps, cle=cle, attendu=attendu)

    def finir(self, chambre_id: int, *, jour: str = JOUR, cle=None, attendu=None, **corps) -> Any:
        return self.post(f"programmes/{jour}/fiches/{chambre_id}/menages/fin", corps, cle=cle, attendu=attendu)

    def annuler(self, chambre_id: int, *, jour: str = JOUR, cle=None, attendu=None) -> Any:
        return self.delete(f"programmes/{jour}/fiches/{chambre_id}/menages/en-cours", cle=cle, attendu=attendu)

    def verifier(self, chambre_id: int, pret: bool, *, jour: str = JOUR, cle=None, attendu=None, **corps) -> Any:
        chemin = f"programmes/{jour}/fiches/{chambre_id}/verifications"
        return self.post(chemin, {"pret": pret, **corps}, cle=cle, attendu=attendu)

    def historique(self, apres: int = 0) -> list[dict]:
        return self.get(f"historique?apres={apres}&limite=200")["elements"]

    def actions(self, apres: int = 0) -> list[str]:
        return [ligne["action"] for ligne in self.historique(apres)]


def connecter(client: TestClient, identifiant: str, hotel_id: int = 0, mot_de_passe: str = MOT_DE_PASSE) -> Appelant:
    corps = {"identifiant": identifiant, "mot_de_passe": mot_de_passe, "mode": "jeton"}
    reponse = client.post("/sessions", json=corps)
    assert reponse.status_code == 201, reponse.text
    return Appelant(client, reponse.json()["jeton"], hotel_id)


@dataclass
class Etablissement:
    id: int
    chambre: int
    chambre_2: int
    admin: Appelant
    gouvernante: Appelant
    reception: Appelant
    menage: Appelant
    maintenance: Appelant
    ids: dict[str, int]


def creer_etablissement(client: TestClient, nom: str) -> Etablissement:
    with nouvelle_session() as db:
        # Le pointage a ses propres tests ; ailleurs, chacun travaille sans pointer.
        hotel = m.Hotel(nom=nom.title(), slug=nom, roles_pointage=[])
        db.add(hotel)
        db.flush()
        etage = m.Etage(hotel_id=hotel.id, numero=1, libelle="1er étage")
        db.add(etage)
        db.flush()
        chambres = [m.Chambre(hotel_id=hotel.id, etage_id=etage.id, nom=n) for n in ("101", "102")]
        db.add_all(chambres)
        ids = {}
        for role in RoleMembre:
            u = m.Utilisateur(identifiant=f"{role}_{nom}", nom=f"{role} {nom}", mot_de_passe_hash=_HASH)
            db.add(u)
            db.flush()
            db.add(m.Membre(hotel_id=hotel.id, utilisateur_id=u.id, role=role))
            ids[role.value] = u.id
        db.commit()
        hotel_id, chambre_ids = hotel.id, [c.id for c in chambres]

    acteurs = {role: connecter(client, f"{role}_{nom}", hotel_id) for role in RoleMembre}
    return Etablissement(
        hotel_id,
        *chambre_ids,
        admin=acteurs[RoleMembre.admin],
        gouvernante=acteurs[RoleMembre.gouvernante],
        reception=acteurs[RoleMembre.receptionniste],
        menage=acteurs[RoleMembre.femme_de_menage],
        maintenance=acteurs[RoleMembre.maintenance],
        ids=ids,
    )


@pytest.fixture
def hotel(client: TestClient) -> Etablissement:
    return creer_etablissement(client, "azur")


@pytest.fixture
def voisin(client: TestClient) -> Etablissement:
    return creer_etablissement(client, "voisin")


@pytest.fixture
def racine(client: TestClient, hotel: Etablissement) -> Appelant:
    """Un super-administrateur."""
    with nouvelle_session() as db:
        db.add(m.Utilisateur(identifiant="racine", nom="Racine", mot_de_passe_hash=_HASH, super_admin=True))
        db.commit()
    return connecter(client, "racine", hotel.id)


@pytest.fixture
def pms(hotel: Etablissement) -> Appelant:
    """Un logiciel de réception muni d'une clé API."""
    cree = hotel.admin.post("cles-api", {"nom": "MaRéceptionniste", "roles": ["receptionniste"]})
    return Appelant(hotel.admin.client, cree["secret"], hotel.id)
