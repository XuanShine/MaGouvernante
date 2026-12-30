"""Des droits réglables par rôle, et des notes ajoutées aux signalements.

Revision ID: 0006_droits_et_notes
Revises: 0005_roles_cle_api
"""

import sqlalchemy as sa

from alembic import op

revision, down_revision = "0006_droits_et_notes", "0005_roles_cle_api"
branch_labels = depends_on = None

DEPART = {
    "roles_preparation": '["admin", "gouvernante", "receptionniste"]',
    "roles_affectation": '["admin", "gouvernante"]',
    "roles_chambres": '["admin", "gouvernante", "receptionniste"]',
}


def upgrade() -> None:
    for colonne, roles in DEPART.items():
        op.add_column("hotel", sa.Column(colonne, sa.JSON(), nullable=False, server_default=roles))
    op.create_table(
        "note_signalement",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("signalement_id", sa.Integer(), nullable=False),
        sa.Column("auteur_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["signalement_id"], ["signalement.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["auteur_id"], ["utilisateur.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("note_signalement") as batch_op:
        batch_op.create_index(batch_op.f("ix_note_signalement_signalement_id"), ["signalement_id"], unique=False)


def downgrade() -> None:
    op.drop_table("note_signalement")
    with op.batch_alter_table("hotel") as batch_op:
        for colonne in reversed(DEPART):
            batch_op.drop_column(colonne)
