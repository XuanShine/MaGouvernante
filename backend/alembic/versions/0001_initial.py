"""Schéma initial MaGouvernante V1.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "hotel",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("fuseau_horaire", sa.String(), server_default="Europe/Paris", nullable=False),
        sa.Column("controle_gouvernante_obligatoire", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("afficher_nom_client", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("pilotage_pms_actif", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("pms_source", sa.String(), nullable=True),
        sa.Column("actif", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hotel_slug", "hotel", ["slug"], unique=True)

    op.create_table(
        "user",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("identifiant", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("pin_hash", sa.String(), nullable=True),
        sa.Column("langue", sa.String(), server_default="fr", nullable=False),
        sa.Column("est_super_admin", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("actif", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_identifiant", "user", ["identifiant"], unique=True)

    op.create_table(
        "membre_hotel",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("actif", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hotel_id", "user_id", name="uq_membre_hotel_user"),
    )
    op.create_index("ix_membre_hotel_hotel_id", "membre_hotel", ["hotel_id"], unique=False)
    op.create_index("ix_membre_hotel_user_id", "membre_hotel", ["user_id"], unique=False)

    op.create_table(
        "session_auth",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("hotel_actif_id", sa.Integer(), nullable=True),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("appareil", sa.String(), server_default="", nullable=False),
        sa.Column("expire_le", sa.DateTime(), nullable=False),
        sa.Column("revoquee_le", sa.DateTime(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_actif_id"], ["hotel.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_session_auth_token_hash", "session_auth", ["token_hash"], unique=True)
    op.create_index("ix_session_auth_user_id", "session_auth", ["user_id"], unique=False)

    op.create_table(
        "cle_api",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("prefixe", sa.String(), nullable=False),
        sa.Column("cle_hash", sa.String(), nullable=False),
        sa.Column("actif", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("derniere_utilisation_le", sa.DateTime(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cle_hash"),
    )
    op.create_index("ix_cle_api_hotel_id", "cle_api", ["hotel_id"], unique=False)

    op.create_table(
        "etage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("libelle", sa.String(), nullable=False),
        sa.Column("ordre", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hotel_id", "numero", name="uq_etage_hotel_numero"),
    )
    op.create_index("ix_etage_hotel_id", "etage", ["hotel_id"], unique=False)

    op.create_table(
        "chambre",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("etage_id", sa.Integer(), nullable=False),
        sa.Column("external_id", sa.String(), nullable=True),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("type_chambre", sa.String(), nullable=True),
        sa.Column("configuration_lits", sa.String(), nullable=True),
        sa.Column("capacite_personnes", sa.Integer(), nullable=True),
        sa.Column("equipements", sa.JSON(), nullable=False),
        sa.Column("notes_permanentes", sa.String(), server_default="", nullable=False),
        sa.Column("duree_estimee_recouche_min", sa.Integer(), nullable=True),
        sa.Column("duree_estimee_depart_min", sa.Integer(), nullable=True),
        sa.Column("statut_courant", sa.String(), nullable=False),
        sa.Column("hors_service", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("statut_modifie_le", sa.DateTime(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.Column("modifie_le", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["etage_id"], ["etage.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hotel_id", "nom", name="uq_chambre_hotel_nom"),
    )
    op.create_index("ix_chambre_etage_id", "chambre", ["etage_id"], unique=False)
    op.create_index("ix_chambre_hotel_id", "chambre", ["hotel_id"], unique=False)
    op.create_index(
        "uq_chambre_hotel_external_id",
        "chambre",
        ["hotel_id", "external_id"],
        unique=True,
        sqlite_where=sa.text("external_id IS NOT NULL"),
        postgresql_where=sa.text("external_id IS NOT NULL"),
    )

    op.create_table(
        "tag_nfc",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column("token", sa.String(), nullable=False),
        sa.Column("uid_materiel", sa.String(), nullable=True),
        sa.Column("emplacement", sa.String(), server_default="", nullable=False),
        sa.Column("actif", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.Column("dernier_scan_le", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tag_nfc_chambre_id", "tag_nfc", ["chambre_id"], unique=False)
    op.create_index("ix_tag_nfc_hotel_id", "tag_nfc", ["hotel_id"], unique=False)
    op.create_index("ix_tag_nfc_hotel_uid", "tag_nfc", ["hotel_id", "uid_materiel"], unique=False)
    op.create_index("ix_tag_nfc_token", "tag_nfc", ["token"], unique=True)

    op.create_table(
        "fiche_chambre_jour",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column("date_jour", sa.Date(), nullable=False),
        sa.Column("source_programme", sa.String(), nullable=False),
        sa.Column("categorie", sa.String(), nullable=False),
        sa.Column("depart_fait", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("arrivee_faite", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("heure_check_out", sa.String(), nullable=True),
        sa.Column("heure_check_in", sa.String(), nullable=True),
        sa.Column("adultes", sa.Integer(), nullable=True),
        sa.Column("enfants", sa.Integer(), nullable=True),
        sa.Column("nom_client", sa.String(), nullable=True),
        sa.Column("etiquettes", sa.JSON(), nullable=False),
        sa.Column("consignes_reception", sa.String(), server_default="", nullable=False),
        sa.Column("bloquee_pms", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("prioritaire", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("programme_sync_le", sa.DateTime(), nullable=True),
        sa.Column("statut_menage", sa.String(), nullable=False),
        sa.Column("assignee_user_id", sa.Integer(), nullable=True),
        sa.Column("notes_menage", sa.String(), server_default="", nullable=False),
        sa.Column("debut_menage_le", sa.DateTime(), nullable=True),
        sa.Column("fin_menage_le", sa.DateTime(), nullable=True),
        sa.Column("valide_le", sa.DateTime(), nullable=True),
        sa.Column("valide_par_user_id", sa.Integer(), nullable=True),
        sa.Column("dernier_scan_nfc_le", sa.DateTime(), nullable=True),
        sa.Column("statut_modifie_le", sa.DateTime(), nullable=False),
        sa.Column("force_par_pms_le", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["assignee_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["valide_par_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chambre_id", "date_jour", name="uq_fiche_chambre_date"),
    )
    op.create_index("ix_fiche_chambre_jour_assignee_user_id", "fiche_chambre_jour", ["assignee_user_id"], unique=False)
    op.create_index("ix_fiche_chambre_jour_chambre_id", "fiche_chambre_jour", ["chambre_id"], unique=False)
    op.create_index("ix_fiche_chambre_jour_date_jour", "fiche_chambre_jour", ["date_jour"], unique=False)
    op.create_index("ix_fiche_chambre_jour_hotel_id", "fiche_chambre_jour", ["hotel_id"], unique=False)
    op.create_index("ix_fiche_hotel_date", "fiche_chambre_jour", ["hotel_id", "date_jour"], unique=False)

    op.create_table(
        "historique_action",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column("fiche_jour_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("type_action", sa.String(), nullable=False),
        sa.Column("ancien_statut", sa.String(), nullable=True),
        sa.Column("nouveau_statut", sa.String(), nullable=True),
        sa.Column("via_nfc", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("tag_nfc_id", sa.Integer(), nullable=True),
        sa.Column("commentaire", sa.String(), server_default="", nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["fiche_jour_id"], ["fiche_chambre_jour.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_nfc_id"], ["tag_nfc.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_historique_action_chambre_id", "historique_action", ["chambre_id"], unique=False)
    op.create_index("ix_historique_action_cree_le", "historique_action", ["cree_le"], unique=False)
    op.create_index("ix_historique_action_hotel_id", "historique_action", ["hotel_id"], unique=False)

    op.create_table(
        "incident",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=False),
        sa.Column("fiche_jour_id", sa.Integer(), nullable=True),
        sa.Column("signale_par_user_id", sa.Integer(), nullable=True),
        sa.Column("categorie", sa.String(), nullable=False),
        sa.Column("gravite", sa.String(), nullable=False),
        sa.Column("statut", sa.String(), nullable=False),
        sa.Column("titre", sa.String(), nullable=False),
        sa.Column("description", sa.String(), server_default="", nullable=False),
        sa.Column("bloquer_chambre", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("resolu_par_user_id", sa.Integer(), nullable=True),
        sa.Column("commentaire_resolution", sa.String(), server_default="", nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.Column("resolu_le", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["chambre_id"], ["chambre.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["fiche_jour_id"], ["fiche_chambre_jour.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolu_par_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["signale_par_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_incident_chambre_id", "incident", ["chambre_id"], unique=False)
    op.create_index("ix_incident_hotel_id", "incident", ["hotel_id"], unique=False)

    op.create_table(
        "photo_incident",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("incident_id", sa.Integer(), nullable=False),
        sa.Column("chemin_fichier", sa.String(), nullable=False),
        sa.Column("taille_octets", sa.Integer(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["incident_id"], ["incident.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_photo_incident_hotel_id", "photo_incident", ["hotel_id"], unique=False)
    op.create_index("ix_photo_incident_incident_id", "photo_incident", ["incident_id"], unique=False)

    op.create_table(
        "evenement_sortant",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("chambre_id", sa.Integer(), nullable=True),
        sa.Column("external_chambre_id", sa.String(), nullable=True),
        sa.Column("type_evenement", sa.String(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evenement_sortant_hotel_id", "evenement_sortant", ["hotel_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_evenement_sortant_hotel_id", table_name="evenement_sortant")
    op.drop_table("evenement_sortant")
    op.drop_index("ix_photo_incident_incident_id", table_name="photo_incident")
    op.drop_index("ix_photo_incident_hotel_id", table_name="photo_incident")
    op.drop_table("photo_incident")
    op.drop_index("ix_incident_hotel_id", table_name="incident")
    op.drop_index("ix_incident_chambre_id", table_name="incident")
    op.drop_table("incident")
    op.drop_index("ix_historique_action_hotel_id", table_name="historique_action")
    op.drop_index("ix_historique_action_cree_le", table_name="historique_action")
    op.drop_index("ix_historique_action_chambre_id", table_name="historique_action")
    op.drop_table("historique_action")
    op.drop_index("ix_fiche_hotel_date", table_name="fiche_chambre_jour")
    op.drop_index("ix_fiche_chambre_jour_hotel_id", table_name="fiche_chambre_jour")
    op.drop_index("ix_fiche_chambre_jour_date_jour", table_name="fiche_chambre_jour")
    op.drop_index("ix_fiche_chambre_jour_chambre_id", table_name="fiche_chambre_jour")
    op.drop_index("ix_fiche_chambre_jour_assignee_user_id", table_name="fiche_chambre_jour")
    op.drop_table("fiche_chambre_jour")
    op.drop_index("ix_tag_nfc_token", table_name="tag_nfc")
    op.drop_index("ix_tag_nfc_hotel_uid", table_name="tag_nfc")
    op.drop_index("ix_tag_nfc_hotel_id", table_name="tag_nfc")
    op.drop_index("ix_tag_nfc_chambre_id", table_name="tag_nfc")
    op.drop_table("tag_nfc")
    op.drop_index("uq_chambre_hotel_external_id", table_name="chambre")
    op.drop_index("ix_chambre_hotel_id", table_name="chambre")
    op.drop_index("ix_chambre_etage_id", table_name="chambre")
    op.drop_table("chambre")
    op.drop_index("ix_etage_hotel_id", table_name="etage")
    op.drop_table("etage")
    op.drop_index("ix_cle_api_hotel_id", table_name="cle_api")
    op.drop_table("cle_api")
    op.drop_index("ix_session_auth_user_id", table_name="session_auth")
    op.drop_index("ix_session_auth_token_hash", table_name="session_auth")
    op.drop_table("session_auth")
    op.drop_index("ix_membre_hotel_user_id", table_name="membre_hotel")
    op.drop_index("ix_membre_hotel_hotel_id", table_name="membre_hotel")
    op.drop_table("membre_hotel")
    op.drop_index("ix_user_identifiant", table_name="user")
    op.drop_table("user")
    op.drop_index("ix_hotel_slug", table_name="hotel")
    op.drop_table("hotel")
