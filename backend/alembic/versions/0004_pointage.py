"""Le pointage : arrivées et départs, et les rôles qui doivent pointer.

Revision ID: 0004_pointage
Revises: 0003_heure_planification
"""

import sqlalchemy as sa

from alembic import op

revision, down_revision = "0004_pointage", "0003_heure_planification"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "hotel",
        sa.Column("roles_pointage", sa.JSON(), nullable=False, server_default='["gouvernante", "femme_de_menage"]'),
    )
    op.create_table(
        "pointage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hotel_id", sa.Integer(), nullable=False),
        sa.Column("auteur_id", sa.Integer(), nullable=False),
        sa.Column("instant", sa.DateTime(timezone=True), nullable=False),
        sa.Column("type", sa.Enum("in", "out", name="typepointage", native_enum=False, length=32), nullable=False),
        sa.ForeignKeyConstraint(["hotel_id"], ["hotel.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["auteur_id"], ["utilisateur.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("pointage") as batch_op:
        batch_op.create_index("ix_pointage_dernier", ["hotel_id", "auteur_id", "instant"], unique=False)


def downgrade() -> None:
    op.drop_table("pointage")
    with op.batch_alter_table("hotel") as batch_op:
        batch_op.drop_column("roles_pointage")
