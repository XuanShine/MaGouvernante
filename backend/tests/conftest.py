from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel

from ma_gouvernante.config import get_settings
from ma_gouvernante.db import create_engine_from_url, get_engine, get_session
from ma_gouvernante.main import create_app
from ma_gouvernante.models import Chambre, Etage, Hotel, MembreHotel, RoleHotel, User
from ma_gouvernante.security import hash_password


@pytest.fixture
def env_setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "test.db"
    media_dir = tmp_path / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    dist_dir = tmp_path / "no_dist"

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("MEDIA_DIR", str(media_dir))
    monkeypatch.setenv("FRONTEND_DIST_DIR", str(dist_dir))
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://gouvernante.test")

    get_settings.cache_clear()
    get_engine.cache_clear()

    engine = create_engine_from_url(f"sqlite:///{db_path}")
    SQLModel.metadata.create_all(engine)

    yield engine, media_dir

    engine.dispose()
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture
def session(env_setup) -> Generator[Session, None, None]:
    engine, _media_dir = env_setup
    with Session(engine) as s:
        yield s


@pytest.fixture
def client(env_setup) -> Generator[TestClient, None, None]:
    engine, _media_dir = env_setup
    app = create_app()

    def _override_session() -> Generator[Session, None, None]:
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = _override_session
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def creer_hotel_et_structure(
    session: Session,
    *,
    nom: str,
    slug: str,
    controle_obligatoire: bool = True,
    afficher_nom_client: bool = False,
) -> tuple[Hotel, Etage, Chambre]:
    hotel = Hotel(
        nom=nom,
        slug=slug,
        controle_gouvernante_obligatoire=controle_obligatoire,
        afficher_nom_client=afficher_nom_client,
    )
    session.add(hotel)
    session.commit()
    session.refresh(hotel)
    assert hotel.id is not None

    etage = Etage(hotel_id=hotel.id, numero=1, libelle="1er étage", ordre=1)
    session.add(etage)
    session.commit()
    session.refresh(etage)
    assert etage.id is not None

    chambre = Chambre(
        hotel_id=hotel.id,
        etage_id=etage.id,
        nom="101",
        position=1,
        type_chambre="Double",
        configuration_lits="1 lit 160",
        capacite_personnes=2,
        equipements=["douche", "balcon"],
        notes_permanentes="Note permanente test",
    )
    session.add(chambre)
    session.commit()
    session.refresh(chambre)
    return hotel, etage, chambre


def creer_utilisateur_membre(
    session: Session,
    *,
    identifiant: str,
    nom: str,
    password: str,
    hotel_id: int | None,
    role: RoleHotel | None,
    est_super_admin: bool = False,
) -> tuple[User, MembreHotel | None]:
    user = User(
        identifiant=identifiant,
        nom=nom,
        password_hash=hash_password(password),
        est_super_admin=est_super_admin,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    assert user.id is not None

    membre: MembreHotel | None = None
    if hotel_id is not None and role is not None:
        membre = MembreHotel(hotel_id=hotel_id, user_id=user.id, role=role)
        session.add(membre)
        session.commit()
        session.refresh(membre)
    return user, membre


def auth_headers(client: TestClient, identifiant: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"identifiant": identifiant, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["token"]
    client.cookies.clear()
    return {"Authorization": f"Bearer {token}"}
