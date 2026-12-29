"""Un incident peut avoir lieu ailleurs que dans une chambre : couloir, réception…

Revision ID: 0002_incidents_hors_chambre
Revises: 0001_socle
"""

import sqlalchemy as sa

from alembic import op

revision = "0002_incidents_hors_chambre"
down_revision = "0001_socle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("incident") as batch_op:
        batch_op.alter_column("chambre_id", existing_type=sa.Integer(), nullable=True)
        batch_op.add_column(sa.Column("etage_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("lieu", sa.String(), nullable=True))
        batch_op.create_foreign_key("fk_incident_etage", "etage", ["etage_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM incident WHERE chambre_id IS NULL")):
        raise RuntimeError("Des incidents hors chambre existent : l'ancien schéma ne peut pas les garder.")
    with op.batch_alter_table("incident") as batch_op:
        batch_op.drop_constraint("fk_incident_etage", type_="foreignkey")
        batch_op.drop_column("lieu")
        batch_op.drop_column("etage_id")
        batch_op.alter_column("chambre_id", existing_type=sa.Integer(), nullable=False)
