from fastapi import APIRouter
from sqlalchemy import text

from ma_gouvernante import VERSION
from ma_gouvernante import schemas as s
from ma_gouvernante.db import SessionDb

routeur = APIRouter(tags=["Système"])


@routeur.get("/sante")
def lire_sante(db: SessionDb) -> s.Sante:
    db.exec(text("SELECT 1"))
    return s.Sante(statut="ok", version=VERSION)
