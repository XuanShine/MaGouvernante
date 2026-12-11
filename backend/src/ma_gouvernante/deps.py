from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlmodel import Session, select

from ma_gouvernante.config import get_settings
from ma_gouvernante.db import get_session
from ma_gouvernante.models import Hotel, MembreHotel, RoleHotel, SessionAuth, User
from ma_gouvernante.security import hash_token


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@dataclass
class HotelDisponible:
    id: int
    nom: str
    slug: str
    role: RoleHotel


@dataclass
class AuthContext:
    user: User
    session_auth: SessionAuth
    hotel: Hotel | None
    membre: MembreHotel | None
    role: RoleHotel | None
    hotels_disponibles: list[HotelDisponible]


def _extract_raw_token(request: Request) -> str | None:
    settings = get_settings()
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ").strip()
        if token:
            return token
    cookie_token = request.cookies.get(settings.COOKIE_NAME)
    if cookie_token:
        return cookie_token
    return None


def _resolve_hotels_disponibles(session: Session, user: User) -> tuple[list[HotelDisponible], dict[int, MembreHotel]]:
    membres = session.exec(
        select(MembreHotel, Hotel)
        .join(Hotel, Hotel.id == MembreHotel.hotel_id)
        .where(
            MembreHotel.user_id == user.id,
            MembreHotel.actif.is_(True),
            Hotel.actif.is_(True),
        )
        .order_by(Hotel.nom)
    ).all()

    membres_par_hotel: dict[int, MembreHotel] = {}
    hotels_map: dict[int, HotelDisponible] = {}
    for membre, hotel in membres:
        assert hotel.id is not None
        membres_par_hotel[hotel.id] = membre
        hotels_map[hotel.id] = HotelDisponible(
            id=hotel.id,
            nom=hotel.nom,
            slug=hotel.slug,
            role=RoleHotel(str(membre.role)),
        )

    if user.est_super_admin:
        tous_hotels = session.exec(select(Hotel).where(Hotel.actif.is_(True)).order_by(Hotel.nom)).all()
        for hotel in tous_hotels:
            assert hotel.id is not None
            if hotel.id not in hotels_map:
                hotels_map[hotel.id] = HotelDisponible(
                    id=hotel.id,
                    nom=hotel.nom,
                    slug=hotel.slug,
                    role=RoleHotel.admin,
                )

    disponibles = sorted(hotels_map.values(), key=lambda h: h.nom.lower())
    return disponibles, membres_par_hotel


def get_current_auth(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> AuthContext:
    raw_token = _extract_raw_token(request)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentification requise")

    token_h = hash_token(raw_token)
    session_auth = session.exec(select(SessionAuth).where(SessionAuth.token_hash == token_h)).first()
    if session_auth is None or session_auth.revoquee_le is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalide ou révoquée")

    if ensure_utc(session_auth.expire_le) <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expirée")

    user = session.get(User, session_auth.user_id)
    if user is None or not user.actif:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Compte désactivé")

    disponibles, membres_par_hotel = _resolve_hotels_disponibles(session, user)
    if not disponibles and not user.est_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Aucun hôtel actif associé à ce compte")

    hotel_actif: Hotel | None = None
    membre_actif: MembreHotel | None = None
    role_actif: RoleHotel | None = None

    ids_autorises = {h.id for h in disponibles}
    cible_hotel_id = session_auth.hotel_actif_id
    if cible_hotel_id not in ids_autorises:
        cible_hotel_id = disponibles[0].id if disponibles else None
        if session_auth.hotel_actif_id != cible_hotel_id:
            session_auth.hotel_actif_id = cible_hotel_id
            session.add(session_auth)
            session.commit()
            session.refresh(session_auth)

    if cible_hotel_id is not None:
        hotel_actif = session.get(Hotel, cible_hotel_id)
        membre_actif = membres_par_hotel.get(cible_hotel_id)
        if membre_actif is not None:
            role_actif = RoleHotel(str(membre_actif.role))
        elif user.est_super_admin:
            role_actif = RoleHotel.admin

    return AuthContext(
        user=user,
        session_auth=session_auth,
        hotel=hotel_actif,
        membre=membre_actif,
        role=role_actif,
        hotels_disponibles=disponibles,
    )


def get_hotel_auth(auth: Annotated[AuthContext, Depends(get_current_auth)]) -> AuthContext:
    if auth.hotel is None or auth.role is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Aucun hôtel actif sélectionné")
    return auth


def require_roles(*roles: RoleHotel) -> Callable[[AuthContext], AuthContext]:
    allowed = set(roles)

    def _checker(auth: Annotated[AuthContext, Depends(get_hotel_auth)]) -> AuthContext:
        if auth.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Droits insuffisants pour cette action")
        return auth

    return _checker


def require_super_admin(auth: Annotated[AuthContext, Depends(get_current_auth)]) -> AuthContext:
    if not auth.user.est_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès réservé au super-administrateur")
    return auth


SessionDep = Annotated[Session, Depends(get_session)]
AuthDep = Annotated[AuthContext, Depends(get_current_auth)]
HotelAuthDep = Annotated[AuthContext, Depends(get_hotel_auth)]
SuperAdminDep = Annotated[AuthContext, Depends(require_super_admin)]
AdminGouvDep = Annotated[AuthContext, Depends(require_roles(RoleHotel.admin, RoleHotel.gouvernante))]
IncidentManagerDep = Annotated[
    AuthContext,
    Depends(require_roles(RoleHotel.admin, RoleHotel.gouvernante, RoleHotel.maintenance)),
]
