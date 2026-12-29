"""Socle : toutes les tables de la version 1.0.

Revision ID: 0001_socle
Revises:
Create Date: 2026-12-22 22:45:04.553033
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_socle"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "hotel",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("fuseau_horaire", sa.String(), nullable=False),
        sa.Column("controle_obligatoire", sa.Boolean(), nullable=False),
        sa.Column("afficher_nom_client", sa.Boolean(), nullable=False),
        sa.Column("programme_pilote", sa.Boolean(), nullable=False),
        sa.Column("actif", sa.Boolean(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "requete_idempotente",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("acteur", sa.String(), nullable=False),
        sa.Column("cle", sa.String(), nullable=False),
        sa.Column("empreinte", sa.String(), nullable=False),
        sa.Column("statut_http", sa.Integer(), nullable=False),
        sa.Column("reponse", sa.JSON(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("acteur", "cle", name="uq_requete_acteur_cle"),
    )
    op.create_table(
        "utilisateur",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("identifiant", sa.String(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("mot_de_passe_hash", sa.String(), nullable=False),
        sa.Column("super_admin", sa.Boolean(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("identifiant"),
    )
    op.create_table(
        "cle_api",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("prefixe", sa.String(), nullable=False),
        sa.Column("cle_hash", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("derniere_utilisation_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoquee_le", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cle_hash"),
    )
    with op.batch_alter_table("cle_api", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_cle_api_hotel_id"), ["hotel_id"], unique=False)

    op.create_table(
        "etage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("libelle", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hotel_id", "numero", name="uq_etage_hotel_numero"),
    )
    with op.batch_alter_table("etage", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_etage_hotel_id"), ["hotel_id"], unique=False)

    op.create_table(
        "membre",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("utilisateur_id", sa.Integer(), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "admin",
                "gouvernante",
                "femme_de_menage",
                "maintenance",
                name="rolemembre",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("actif", sa.Boolean(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["utilisateur_id"], ["utilisateur.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hotel_id", "utilisateur_id", name="uq_membre_hotel_utilisateur"),
    )
    with op.batch_alter_table("membre", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_membre_hotel_id"), ["hotel_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_membre_utilisateur_id"), ["utilisateur_id"], unique=False)

    op.create_table(
        "session_connexion",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("utilisateur_id", sa.Integer(), nullable=False),
        sa.Column("jeton_hash", sa.String(), nullable=False),
        sa.Column("appareil", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expire_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["utilisateur_id"], ["utilisateur.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("jeton_hash"),
    )
    with op.batch_alter_table("session_connexion", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_session_connexion_utilisateur_id"), ["utilisateur_id"], unique=False)

    op.create_table(
        "chambre",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("etage_id", sa.Integer(), nullable=False),
        sa.Column("reference_externe", sa.String(), nullable=True),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("ordre", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(), nullable=True),
        sa.Column("lits", sa.String(), nullable=True),
        sa.Column("capacite", sa.Integer(), nullable=True),
        sa.Column("equipements", sa.JSON(), nullable=False),
        sa.Column("notes", sa.String(), nullable=False),
        sa.Column("duree_recouche_min", sa.Integer(), nullable=True),
        sa.Column("duree_depart_min", sa.Integer(), nullable=True),
        sa.Column("hors_service", sa.Boolean(), nullable=False),
        sa.Column("hors_service_motif", sa.String(), nullable=True),
        sa.Column("hors_service_depuis", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hors_service_par_incident", sa.Boolean(), nullable=False),
        sa.Column("archivee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["etage_id"], ["etage.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hotel_id", "reference_externe", name="uq_chambre_hotel_reference"),
    )
    with op.batch_alter_table("chambre", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_chambre_etage_id"), ["etage_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_chambre_hotel_id"), ["hotel_id"], unique=False)
        batch_op.create_index(
            "uq_chambre_hotel_nom",
            ["hotel_id", "nom"],
            unique=True,
            sqlite_where=sa.text("archivee_le IS NULL"),
            postgresql_where=sa.text("archivee_le IS NULL"),
        )

    op.create_table(
        "evenement",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "hotel.modifie",
                "structure.modifiee",
                "chambre.scannee",
                "chambre.hors_service",
                "chambre.en_service",
                "programme.remplace",
                "fiche.modifiee",
                "fiche.affectee",
                "fiche.statut_change",
                "incident.signale",
                "incident.modifie",
                name="typeevenement",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("chambre_id", sa.Integer(), nullable=True),
        sa.Column("jour", sa.Date(), nullable=True),
        sa.Column(
            "acteur_nature",
            sa.Enum("utilisateur", "cle_api", name="natureacteur", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("acteur_id", sa.Integer(), nullable=True),
        sa.Column("acteur_nom", sa.String(), nullable=False),
        sa.Column("donnees", sa.JSON(), nullable=False),
        sa.Column("effectue_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sqlite_autoincrement=True,
    )
    with op.batch_alter_table("evenement", schema=None) as batch_op:
        batch_op.create_index("ix_evenement_chambre_id", ["chambre_id", "id"], unique=False)
        batch_op.create_index("ix_evenement_hotel_id", ["hotel_id", "id"], unique=False)

    op.create_table(
        "fiche",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column(
            "categorie",
            sa.Enum(
                "enchainement",
                "arrivee",
                "depart",
                "recouche",
                "bloquee",
                "libre",
                name="categoriemenage",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("depart_fait", sa.Boolean(), nullable=False),
        sa.Column("arrivee_faite", sa.Boolean(), nullable=False),
        sa.Column("heure_depart", sa.String(), nullable=True),
        sa.Column("heure_arrivee", sa.String(), nullable=True),
        sa.Column("adultes", sa.Integer(), nullable=True),
        sa.Column("enfants", sa.Integer(), nullable=True),
        sa.Column("nom_client", sa.String(), nullable=True),
        sa.Column("etiquettes", sa.JSON(), nullable=False),
        sa.Column("consignes", sa.String(), nullable=False),
        sa.Column("prioritaire", sa.Boolean(), nullable=False),
        sa.Column(
            "source", sa.Enum("manuel", "pms", name="sourceprogramme", native_enum=False, length=32), nullable=False
        ),
        sa.Column(
            "statut",
            sa.Enum(
                "a_faire",
                "en_cours",
                "a_controler",
                "prete",
                "ne_pas_deranger",
                "refus_recouche",
                name="statutmenage",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("statut_depuis", sa.DateTime(timezone=True), nullable=True),
        sa.Column("affectee_a_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("debut_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fin_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("controle_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("controle_par_id", sa.Integer(), nullable=True),
        sa.Column("dernier_scan_le", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["affectee_a_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["controle_par_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chambre_id", "jour", name="uq_fiche_chambre_jour"),
    )
    with op.batch_alter_table("fiche", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_fiche_affectee_a_id"), ["affectee_a_id"], unique=False)
        batch_op.create_index("ix_fiche_hotel_jour", ["hotel_id", "jour"], unique=False)

    op.create_table(
        "incident",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column(
            "categorie",
            sa.Enum(
                "plomberie",
                "electricite",
                "mobilier",
                "climatisation",
                "serrurerie",
                "proprete",
                "linge",
                "autre",
                name="categorieincident",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "gravite",
            sa.Enum("mineur", "majeur", "bloquant", name="graviteincident", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column(
            "statut",
            sa.Enum("ouvert", "en_cours", "resolu", "ignore", name="statutincident", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("titre", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("signale_par_id", sa.Integer(), nullable=True),
        sa.Column("signale_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("clos_par_id", sa.Integer(), nullable=True),
        sa.Column("clos_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("commentaire_resolution", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["clos_par_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["signale_par_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("incident", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_incident_chambre_id"), ["chambre_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_incident_hotel_id"), ["hotel_id"], unique=False)

    op.create_table(
        "pastille",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column("jeton", sa.String(), nullable=False),
        sa.Column("emplacement", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dernier_scan_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoquee_le", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("jeton"),
    )
    with op.batch_alter_table("pastille", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_pastille_chambre_id"), ["chambre_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_pastille_hotel_id"), ["hotel_id"], unique=False)

    op.create_table(
        "photo",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("incident_id", sa.Integer(), nullable=False),
        sa.Column("chemin", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["incident_id"], ["incident.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("photo", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_photo_hotel_id"), ["hotel_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_photo_incident_id"), ["incident_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("photo", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_photo_incident_id"))
        batch_op.drop_index(batch_op.f("ix_photo_hotel_id"))

    op.drop_table("photo")
    with op.batch_alter_table("pastille", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_pastille_hotel_id"))
        batch_op.drop_index(batch_op.f("ix_pastille_chambre_id"))

    op.drop_table("pastille")
    with op.batch_alter_table("incident", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_incident_hotel_id"))
        batch_op.drop_index(batch_op.f("ix_incident_chambre_id"))

    op.drop_table("incident")
    with op.batch_alter_table("fiche", schema=None) as batch_op:
        batch_op.drop_index("ix_fiche_hotel_jour")
        batch_op.drop_index(batch_op.f("ix_fiche_affectee_a_id"))

    op.drop_table("fiche")
    with op.batch_alter_table("evenement", schema=None) as batch_op:
        batch_op.drop_index("ix_evenement_hotel_id")
        batch_op.drop_index("ix_evenement_chambre_id")

    op.drop_table("evenement")
    with op.batch_alter_table("chambre", schema=None) as batch_op:
        batch_op.drop_index(
            "uq_chambre_hotel_nom",
            sqlite_where=sa.text("archivee_le IS NULL"),
            postgresql_where=sa.text("archivee_le IS NULL"),
        )
        batch_op.drop_index(batch_op.f("ix_chambre_hotel_id"))
        batch_op.drop_index(batch_op.f("ix_chambre_etage_id"))

    op.drop_table("chambre")
    with op.batch_alter_table("session_connexion", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_session_connexion_utilisateur_id"))

    op.drop_table("session_connexion")
    with op.batch_alter_table("membre", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_membre_utilisateur_id"))
        batch_op.drop_index(batch_op.f("ix_membre_hotel_id"))

    op.drop_table("membre")
    with op.batch_alter_table("etage", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_etage_hotel_id"))

    op.drop_table("etage")
    with op.batch_alter_table("cle_api", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_cle_api_hotel_id"))

    op.drop_table("cle_api")
    op.drop_table("utilisateur")
    op.drop_table("requete_idempotente")
    op.drop_table("hotel")
