from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

import yaml
from fastapi import APIRouter, FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.routing import APIRoute
from sqlalchemy import delete
from starlette.exceptions import HTTPException

from ma_gouvernante import VERSION, erreurs
from ma_gouvernante import modeles as m
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.db import maintenant, nouvelle_session
from ma_gouvernante.idempotence import DUREE_CONSERVATION_JOURS
from ma_gouvernante.routes import (
    administrateurs,
    cles_api,
    equipe,
    historique,
    hotels,
    menage,
    pointage,
    programme,
    session,
    signalements,
    structure,
    systeme,
)

PREFIXE = "/api/v1"
_ERREUR = {
    "description": "Erreur",
    "content": {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Probleme"}}},
}


def _identifiant_operation(route: APIRoute) -> str:
    """`lire_programme` devient `lireProgramme` : le nom de la fonction est celui de l'opération du contrat."""
    premier, *suite = route.name.split("_")
    return premier + "".join(mot.capitalize() for mot in suite)


def _purger() -> None:
    with nouvelle_session() as db:
        db.exec(delete(m.SessionConnexion).where(m.SessionConnexion.expire_le < maintenant()))
        limite = maintenant() - timedelta(days=DUREE_CONSERVATION_JOURS)
        db.exec(delete(m.RequeteIdempotente).where(m.RequeteIdempotente.cree_le < limite))
        db.commit()


@asynccontextmanager
async def _cycle_de_vie(_app: FastAPI) -> AsyncIterator[None]:
    await run_in_threadpool(_purger)
    yield


def creer_api() -> APIRouter:
    api = APIRouter(prefix=PREFIXE, responses={"default": _ERREUR})
    for module in (
        systeme,
        session,
        hotels,
        administrateurs,
        equipe,
        pointage,
        cles_api,
        structure,
        programme,
        menage,
        signalements,
        historique,
    ):
        api.include_router(module.routeur)
    return api


def _servir_interface(app: FastAPI, dossier: Path) -> None:
    racine = dossier.resolve()

    @app.get("/{chemin:path}", include_in_schema=False)
    def interface(chemin: str) -> FileResponse:
        if chemin == "api" or chemin.startswith("api/"):
            raise HTTPException(404)
        fichier = (racine / chemin).resolve()
        if not (chemin and fichier.is_relative_to(racine) and fichier.is_file()):
            # Toute autre adresse est une page de l'application.
            fichier = racine / "index.html"
        # Les fichiers de assets/ portent leur empreinte dans leur nom ; les autres doivent être revérifiés.
        durable = fichier.is_relative_to(racine / "assets")
        cache = "public, max-age=31536000, immutable" if durable else "no-cache"
        return FileResponse(fichier, headers={"Cache-Control": cache})


def creer_app() -> FastAPI:
    reglages = lire_reglages()
    app = FastAPI(
        title="MaGouvernante",
        version=VERSION,
        lifespan=_cycle_de_vie,
        openapi_url=f"{PREFIXE}/openapi.json",
        docs_url=f"{PREFIXE}/docs",
        redoc_url=None,
        generate_unique_id_function=_identifiant_operation,
        separate_input_output_schemas=False,
    )
    # On publie le contrat écrit à la main, pas le schéma déduit du code. tests/test_contrat.py garantit
    # que les deux disent la même chose.
    contrat = yaml.safe_load(reglages.OPENAPI_PATH.read_text(encoding="utf-8"))
    app.openapi = lambda: contrat

    if reglages.CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware, allow_origins=reglages.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"]
        )
    erreurs.installer(app)
    app.include_router(creer_api())
    if (reglages.FRONTEND_DIST_DIR / "index.html").is_file():
        _servir_interface(app, reglages.FRONTEND_DIST_DIR)
    return app
