"""Socle : toutes les tables de la version 2.0.

Revision ID: 0001_fiches
Revises:
Create Date: 2026-12-29 02:05:03.423312
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_fiches"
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
                "receptionniste",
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
        "fiche_menage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "depart",
                "recouche",
                "recouche_plus",
                "changement_chambre",
                "ne_pas_faire",
                "autre",
                name="typemenage",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("heure_depart", sa.String(), nullable=True),
        sa.Column("heure_arrivee", sa.String(), nullable=True),
        sa.Column("parti", sa.Boolean(), nullable=False),
        sa.Column("ne_pas_deranger", sa.Boolean(), nullable=False),
        sa.Column("affecte_a_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["affecte_a_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chambre_id", "jour", name="uq_fiche_menage_chambre_jour"),
    )
    with op.batch_alter_table("fiche_menage", schema=None) as batch_op:
        batch_op.create_index("ix_fiche_menage_hotel_jour", ["hotel_id", "jour"], unique=False)

    op.create_table(
        "menage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("fiche_id", sa.Integer(), nullable=False),
        sa.Column("auteur_id", sa.Integer(), nullable=True),
        sa.Column("debut", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fin", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["auteur_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["fiche_id"], ["fiche_menage.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("menage", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_menage_fiche_id"), ["fiche_id"], unique=False)
        batch_op.create_index(
            "uq_menage_en_cours",
            ["fiche_id", "auteur_id"],
            unique=True,
            sqlite_where=sa.text("fin IS NULL"),
            postgresql_where=sa.text("fin IS NULL"),
        )

    op.create_table(
        "verification",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("fiche_id", sa.Integer(), nullable=False),
        sa.Column("auteur_id", sa.Integer(), nullable=True),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pret", sa.Boolean(), nullable=False),
        sa.Column("note", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["auteur_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["fiche_id"], ["fiche_menage.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("verification", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_verification_fiche_id"), ["fiche_id"], unique=False)

    op.create_table(
        "signalement",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=True),
        sa.Column("verification_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("urgent", sa.Boolean(), nullable=False),
        sa.Column("auteur_id", sa.Integer(), nullable=True),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolu_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolu_par_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["auteur_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolu_par_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["verification_id"], ["verification.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("signalement", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_signalement_chambre_id"), ["chambre_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_signalement_hotel_id"), ["hotel_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_signalement_verification_id"), ["verification_id"], unique=False)

    op.create_table(
        "historique",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column(
            "action",
            sa.Enum(
                "hotel.modifie",
                "structure.modifiee",
                "fiche.creee",
                "fiche.modifiee",
                "fiche.affectee",
                "fiche.supprimee",
                "menage.commence",
                "menage.fini",
                "menage.annule",
                "verification.faite",
                "signalement.cree",
                "signalement.modifie",
                "signalement.resolu",
                "signalement.rouvert",
                name="actionhistorique",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "auteur_nature",
            sa.Enum("utilisateur", "cle_api", name="natureauteur", native_enum=False, length=32),
            nullable=False,
        ),
        sa.Column("auteur_id", sa.Integer(), nullable=True),
        sa.Column("auteur_nom", sa.String(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=True),
        sa.Column("fiche_id", sa.Integer(), nullable=True),
        sa.Column("signalement_id", sa.Integer(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["fiche_id"], ["fiche_menage.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["signalement_id"], ["signalement.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sqlite_autoincrement=True,
    )
    with op.batch_alter_table("historique", schema=None) as batch_op:
        batch_op.create_index("ix_historique_chambre_id", ["chambre_id", "id"], unique=False)
        batch_op.create_index(batch_op.f("ix_historique_fiche_id"), ["fiche_id"], unique=False)
        batch_op.create_index("ix_historique_hotel_id", ["hotel_id", "id"], unique=False)
        batch_op.create_index(batch_op.f("ix_historique_signalement_id"), ["signalement_id"], unique=False)

    op.create_table(
        "photo",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("signalement_id", sa.Integer(), nullable=False),
        sa.Column("chemin", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["signalement_id"], ["signalement.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("photo", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_photo_hotel_id"), ["hotel_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_photo_signalement_id"), ["signalement_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("photo", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_photo_signalement_id"))
        batch_op.drop_index(batch_op.f("ix_photo_hotel_id"))

    op.drop_table("photo")
    with op.batch_alter_table("historique", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_historique_signalement_id"))
        batch_op.drop_index("ix_historique_hotel_id")
        batch_op.drop_index(batch_op.f("ix_historique_fiche_id"))
        batch_op.drop_index("ix_historique_chambre_id")

    op.drop_table("historique")
    with op.batch_alter_table("signalement", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_signalement_verification_id"))
        batch_op.drop_index(batch_op.f("ix_signalement_hotel_id"))
        batch_op.drop_index(batch_op.f("ix_signalement_chambre_id"))

    op.drop_table("signalement")
    with op.batch_alter_table("verification", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_verification_fiche_id"))

    op.drop_table("verification")
    with op.batch_alter_table("menage", schema=None) as batch_op:
        batch_op.drop_index(
            "uq_menage_en_cours", sqlite_where=sa.text("fin IS NULL"), postgresql_where=sa.text("fin IS NULL")
        )
        batch_op.drop_index(batch_op.f("ix_menage_fiche_id"))

    op.drop_table("menage")
    with op.batch_alter_table("fiche_menage", schema=None) as batch_op:
        batch_op.drop_index("ix_fiche_menage_hotel_jour")

    op.drop_table("fiche_menage")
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
