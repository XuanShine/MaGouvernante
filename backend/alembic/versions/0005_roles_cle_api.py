"""Une clé API a un ou plusieurs rôles. Celles d'avant étaient toutes faites pour la réception.

Revision ID: 0005_roles_cle_api
Revises: 0004_pointage
"""

import sqlalchemy as sa

from alembic import op

revision, down_revision = "0005_roles_cle_api", "0004_pointage"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("cle_api", sa.Column("roles", sa.JSON(), nullable=False, server_default='["receptionniste"]'))


def downgrade() -> None:
    with op.batch_alter_table("cle_api") as batch_op:
        batch_op.drop_column("roles")
