"""Les migrations, sur une base SQLite à part : c'est là qu'elles sont le plus délicates."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import text

from alembic import command
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.db import creer_moteur

DONNEES = """
INSERT INTO hotel (id, nom, slug, fuseau_horaire, controle_obligatoire, afficher_nom_client, programme_pilote, actif,
                   cree_le) VALUES (1, 'Azur', 'azur', 'Europe/Paris', 1, 0, 0, 1, '2026-12-24');
INSERT INTO etage (id, hotel_id, numero, libelle) VALUES (1, 1, 1, '1er étage');
INSERT INTO chambre (id, hotel_id, etage_id, nom, ordre, equipements, notes, hors_service, hors_service_par_incident,
                     cree_le) VALUES (1, 1, 1, '101', 0, '[]', '', 0, 0, '2026-12-24');
INSERT INTO incident (id, hotel_id, chambre_id, categorie, gravite, statut, titre, description, commentaire_resolution,
                      signale_le) VALUES (1, 1, 1, 'autre', 'mineur', 'ouvert', 'Fuite', '', '', '2026-12-24');
INSERT INTO photo (id, hotel_id, incident_id, chemin, cree_le) VALUES (1, 1, 1, 'p.webp', '2026-12-24');
"""


def test_migrer_garde_les_donnees(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    adresse = f"sqlite:///{tmp_path}/migrations.db"
    monkeypatch.setenv("DATABASE_URL", adresse)
    lire_reglages.cache_clear()
    config = Config(Path(__file__).parents[1] / "alembic.ini")
    moteur = creer_moteur(adresse)

    command.upgrade(config, "0001_socle")
    with moteur.begin() as connexion:
        for requete in filter(str.strip, DONNEES.split(";")):
            connexion.execute(text(requete))

    command.upgrade(config, "head")
    command.check(config)  # Les tables obtenues sont celles que décrit `modeles.py`.
    with moteur.begin() as connexion:
        lire = "SELECT incident.titre, chambre_id, photo.chemin FROM incident JOIN photo ON incident_id = incident.id"
        assert connexion.execute(text(lire)).all() == [("Fuite", 1, "p.webp")]
        connexion.execute(text("UPDATE incident SET chambre_id = NULL, lieu = 'Couloir', etage_id = 1"))

    with pytest.raises(RuntimeError, match="hors chambre"):
        command.downgrade(config, "0001_socle")
    with moteur.begin() as connexion:
        connexion.execute(text("UPDATE incident SET chambre_id = 1, lieu = NULL, etage_id = NULL"))
    command.downgrade(config, "0001_socle")
    with moteur.connect() as connexion:
        assert connexion.execute(text(lire)).all() == [("Fuite", 1, "p.webp")]
    moteur.dispose()
