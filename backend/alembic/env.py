from logging.config import fileConfig

from sqlmodel import AutoString, SQLModel

from alembic import context
from ma_gouvernante import modeles  # noqa: F401 (déclare les tables)
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.db import DateHeureUTC, creer_moteur

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def _ecrire_type(genre: str, objet, _contexte) -> str | bool:
    """Les migrations ne dépendent pas du code de l'application, qui changera après elles."""
    if genre == "type" and isinstance(objet, DateHeureUTC):
        return "sa.DateTime(timezone=True)"
    if genre == "type" and isinstance(objet, AutoString):
        return "sa.String()"
    return False


options = {
    "target_metadata": SQLModel.metadata,
    "render_item": _ecrire_type,
    "render_as_batch": True,
}

if context.is_offline_mode():
    context.configure(url=lire_reglages().DATABASE_URL, literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    with creer_moteur(lire_reglages().DATABASE_URL).connect() as connexion:
        sqlite = connexion.dialect.name == "sqlite"
        if sqlite:
            # SQLite ne modifie pas une table : Alembic la recopie puis supprime l'ancienne. Avec les clés
            # étrangères actives, cette suppression viderait en cascade les tables qui en dépendent.
            connexion.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connexion.commit()
        context.configure(connection=connexion, **options)
        with context.begin_transaction():
            context.run_migrations()
        if sqlite and (orphelins := connexion.exec_driver_sql("PRAGMA foreign_key_check").all()):
            raise RuntimeError(f"Liens rompus après migration : {orphelins[:5]}")
