"""Un super-administrateur ne fait partie d'aucune équipe : il crée les hôtels et choisit leurs administrateurs.

Revision ID: 0007_super_admin_hors_hotels
Revises: 0006_droits_et_notes
"""

import sqlalchemy as sa

from alembic import op

revision, down_revision = "0007_super_admin_hors_hotels", "0006_droits_et_notes"
branch_labels = depends_on = None


def upgrade() -> None:
    membre = sa.table("membre", sa.column("utilisateur_id", sa.Integer()))
    utilisateur = sa.table("utilisateur", sa.column("id", sa.Integer()), sa.column("super_admin", sa.Boolean()))
    super_admins = sa.select(utilisateur.c.id).where(utilisateur.c.super_admin.is_(True))
    op.execute(membre.delete().where(membre.c.utilisateur_id.in_(super_admins)))


def downgrade() -> None:
    """Rien à défaire : la version précédente donnait déjà tous les droits au super-administrateur."""
