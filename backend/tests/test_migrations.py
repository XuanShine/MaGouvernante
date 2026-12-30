"""Les migrations, sur une base SQLite à part : c'est là qu'elles sont le plus délicates."""

import json
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import text

from alembic import command
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.db import creer_moteur

DOSSIER = Path(__file__).parents[1] / "alembic"

AVANT_0002 = """
INSERT INTO hotel (id, nom, slug, fuseau_horaire, actif, cree_le) VALUES (1, 'Azur', 'azur', 'Europe/Paris', 1, '2026');
INSERT INTO utilisateur (id, identifiant, nom, mot_de_passe_hash, super_admin, cree_le)
    VALUES (7, 'lina', 'Lina', '', 0, '2026');
INSERT INTO etage (id, hotel_id, numero, libelle) VALUES (1, 1, 1, '1er');
INSERT INTO chambre (id, hotel_id, etage_id, nom, ordre, equipements, notes, cree_le)
    VALUES (1, 1, 1, '101', 0, '[]', '', '2026'), (2, 1, 1, '102', 1, '[]', '', '2026');
INSERT INTO fiche_menage (id, hotel_id, chambre_id, jour, type, parti, ne_pas_deranger, affecte_a_id, note, cree_le)
    VALUES (1, 1, 1, '2026-12-24', 'depart', 0, 0, 7, '', '2026'),
           (2, 1, 2, '2026-12-24', 'depart', 0, 0, NULL, '', '2026');
INSERT INTO menage (id, fiche_id, auteur_id, debut) VALUES (1, 1, 7, '2026-12-24');
INSERT INTO historique (id, hotel_id, action, auteur_nature, auteur_nom, fiche_id, details, cree_le) VALUES
    (1, 1, 'fiche.affectee', 'utilisateur', 'Nadia', 1, '{"jour": "J", "affecte_a_id": 7, "nom": "Lina"}', '2026'),
    (2, 1, 'fiche.affectee', 'utilisateur', 'Nadia', 2, '{"jour": "J", "affecte_a_id": null, "nom": null}', '2026'),
    (3, 1, 'fiche.modifiee', 'utilisateur', 'Nadia', 1, '{"champs": {"parti": true}}', '2026');
INSERT INTO cle_api (id, hotel_id, nom, prefixe, cle_hash, cree_le) VALUES (1, 1, 'PMS', 'mg_', '', '2026');
"""


AVANT_0007 = """
INSERT INTO hotel (id, nom, slug, fuseau_horaire, heure_planification, roles_pointage, actif, cree_le)
    VALUES (1, 'Azur', 'azur', 'Europe/Paris', '18:00', '[]', 1, '2026');
INSERT INTO utilisateur (id, identifiant, nom, mot_de_passe_hash, super_admin, cree_le)
    VALUES (1, 'racine', 'Racine', '', 1, '2026'), (2, 'claire', 'Claire', '', 0, '2026');
INSERT INTO membre (id, hotel_id, utilisateur_id, role, actif, cree_le)
    VALUES (1, 1, 1, 'admin', 1, '2026'), (2, 1, 2, 'admin', 1, '2026');
"""


@pytest.fixture
def adresse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    adresse = f"sqlite:///{tmp_path}/migrations.db"
    monkeypatch.setenv("DATABASE_URL", adresse)
    lire_reglages.cache_clear()
    return adresse


def test_les_migrations_donnent_les_tables_de_modeles(adresse: str) -> None:
    config = Config(DOSSIER.parent / "alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    command.downgrade(config, "base")
    command.upgrade(config, "head")


def test_une_personne_par_chambre_devient_une_liste(adresse: str) -> None:
    """Sous SQLite, Alembic recopie `fiche_menage` puis supprime l'ancienne : `env.py` doit empêcher la cascade."""
    config = Config(DOSSIER.parent / "alembic.ini")
    command.upgrade(config, "0001_fiches")
    moteur = creer_moteur(adresse)

    def lire(requete: str) -> list[tuple]:
        with moteur.connect() as connexion:
            return [tuple(ligne) for ligne in connexion.execute(text(requete))]

    with moteur.begin() as connexion:
        for requete in filter(str.strip, AVANT_0002.split(";")):
            connexion.exec_driver_sql(requete)

    command.upgrade(config, "head")
    assert lire("SELECT fiche_id, utilisateur_id FROM affectation") == [(1, 7)]
    assert lire("SELECT id, fiche_id, auteur_id FROM menage") == [(1, 1, 7)], "les ménages survivent à la recopie"
    assert lire("SELECT nom, heure_planification, roles_pointage FROM hotel") == [
        ("Azur", "18:00", '["gouvernante", "femme_de_menage"]')
    ]
    assert lire("SELECT roles_preparation, roles_affectation, roles_chambres FROM hotel") == [
        (
            '["admin", "gouvernante", "receptionniste"]',
            '["admin", "gouvernante"]',
            '["admin", "gouvernante", "receptionniste"]',
        )
    ]
    assert lire("SELECT nom, roles FROM cle_api") == [("PMS", '["receptionniste"]')]
    assert [json.loads(d) for (d,) in lire("SELECT details FROM historique ORDER BY id")] == [
        {"jour": "J", "affecte_ids": [7], "noms": ["Lina"]},
        {"jour": "J", "affecte_ids": [], "noms": []},
        {"champs": {"parti": True}},
    ]

    command.downgrade(config, "0001_fiches")
    assert lire("SELECT id, affecte_a_id FROM fiche_menage ORDER BY id") == [(1, 7), (2, None)]
    assert json.loads(lire("SELECT details FROM historique ORDER BY id")[0][0])["nom"] == "Lina"
    moteur.dispose()


def test_le_super_admin_quitte_les_equipes(adresse: str) -> None:
    config = Config(DOSSIER.parent / "alembic.ini")
    command.upgrade(config, "0006_droits_et_notes")
    moteur = creer_moteur(adresse)
    with moteur.begin() as connexion:
        for requete in filter(str.strip, AVANT_0007.split(";")):
            connexion.exec_driver_sql(requete)
    command.upgrade(config, "head")
    with moteur.connect() as connexion:
        assert connexion.execute(text("SELECT utilisateur_id FROM membre")).scalars().all() == [2]
        assert connexion.execute(text("SELECT count(*) FROM utilisateur")).scalar() == 2
    moteur.dispose()
