"""Une chambre peut être confiée à plusieurs personnes.

Revision ID: 0002_affectations
Revises: 0001_fiches
"""

import sqlalchemy as sa

from alembic import op

revision, down_revision = "0002_affectations", "0001_fiches"
branch_labels = depends_on = None

historique = sa.table("historique", sa.column("id"), sa.column("action"), sa.column("details", sa.JSON()))


def _reecrire_historique(convertir) -> None:
    connexion = op.get_bind()
    lignes = connexion.execute(
        sa.select(historique.c.id, historique.c.details).where(historique.c.action == "fiche.affectee")
    ).all()
    for id_, details in lignes:
        connexion.execute(historique.update().where(historique.c.id == id_).values(details=convertir(dict(details))))


def upgrade() -> None:
    op.create_table(
        "affectation",
        sa.Column("fiche_id", sa.Integer(), nullable=False),
        sa.Column("utilisateur_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["fiche_id"], ["fiche_menage.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["utilisateur_id"], ["utilisateur.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("fiche_id", "utilisateur_id"),
    )
    with op.batch_alter_table("affectation") as batch_op:
        batch_op.create_index("ix_affectation_utilisateur_id", ["utilisateur_id"], unique=False)
    op.execute(
        "INSERT INTO affectation (fiche_id, utilisateur_id) "
        "SELECT id, affecte_a_id FROM fiche_menage WHERE affecte_a_id IS NOT NULL"
    )
    with op.batch_alter_table("fiche_menage") as batch_op:
        batch_op.drop_column("affecte_a_id")

    def convertir(details: dict) -> dict:
        qui, nom = details.pop("affecte_a_id", None), details.pop("nom", None)
        return details | {"affecte_ids": [qui] if qui else [], "noms": [nom] if nom else []}

    _reecrire_historique(convertir)


def downgrade() -> None:
    """Une seule personne par chambre : la première est gardée."""
    with op.batch_alter_table("fiche_menage") as batch_op:
        batch_op.add_column(sa.Column("affecte_a_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fiche_menage_affecte_a_id_fkey", "utilisateur", ["affecte_a_id"], ["id"], ondelete="SET NULL"
        )
    op.execute(
        "UPDATE fiche_menage SET affecte_a_id = "
        "(SELECT min(utilisateur_id) FROM affectation WHERE fiche_id = fiche_menage.id)"
    )
    op.drop_table("affectation")

    def convertir(details: dict) -> dict:
        ids, noms = details.pop("affecte_ids", []), details.pop("noms", [])
        return details | {"affecte_a_id": ids[0] if ids else None, "nom": noms[0] if noms else None}

    _reecrire_historique(convertir)
