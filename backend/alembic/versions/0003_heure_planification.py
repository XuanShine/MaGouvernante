"""L'heure à partir de laquelle on prépare la liste du lendemain.

Revision ID: 0003_heure_planification
Revises: 0002_affectations
"""

import sqlalchemy as sa

from alembic import op

revision, down_revision = "0003_heure_planification", "0002_affectations"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("hotel", sa.Column("heure_planification", sa.String(), nullable=False, server_default="18:00"))


def downgrade() -> None:
    with op.batch_alter_table("hotel") as batch_op:
        batch_op.drop_column("heure_planification")
