from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ma_gouvernante.config import get_settings
from ma_gouvernante.routers import auth, hotels, incidents, menage, nfc, structure, users


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="MaGouvernante API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router)
    app.include_router(hotels.router)
    app.include_router(users.router)
    app.include_router(structure.router)
    app.include_router(nfc.router)
    app.include_router(menage.router)
    app.include_router(incidents.router)

    dist_dir = settings.FRONTEND_DIST_DIR
    if dist_dir.is_dir():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        dist_resolved = dist_dir.resolve()

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint introuvable")
            if full_path:
                candidat = (dist_resolved / Path(full_path)).resolve()
                if candidat.is_relative_to(dist_resolved) and candidat.is_file():
                    return FileResponse(candidat)
            index_file = dist_resolved / "index.html"
            if not index_file.is_file():
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Frontend non compilé")
            return FileResponse(index_file)

    return app


app = create_app()
