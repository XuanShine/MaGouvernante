from datetime import timedelta

from fastapi import APIRouter, HTTPException, Response, status
from sqlmodel import select

from ma_gouvernante.config import get_settings
from ma_gouvernante.deps import AuthContext, AuthDep, SessionDep, _resolve_hotels_disponibles
from ma_gouvernante.models import Hotel, RoleHotel, SessionAuth, User, utcnow
from ma_gouvernante.schemas import (
    AuthMeOut,
    HotelDisponibleOut,
    HotelOut,
    LoginIn,
    SessionOut,
    SwitchHotelIn,
    UserMeOut,
)
from ma_gouvernante.security import generer_token_session, hash_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_hotel_out(hotel: Hotel | None) -> HotelOut | None:
    if hotel is None:
        return None
    assert hotel.id is not None
    return HotelOut(
        id=hotel.id,
        nom=hotel.nom,
        slug=hotel.slug,
        fuseau_horaire=hotel.fuseau_horaire,
        controle_gouvernante_obligatoire=hotel.controle_gouvernante_obligatoire,
        afficher_nom_client=hotel.afficher_nom_client,
        pilotage_pms_actif=hotel.pilotage_pms_actif,
        pms_source=hotel.pms_source,
        actif=hotel.actif,
        cree_le=hotel.cree_le,
    )


def _to_auth_me_out(auth: AuthContext, raw_token: str | None = None) -> AuthMeOut:
    assert auth.user.id is not None and auth.session_auth.id is not None
    return AuthMeOut(
        user=UserMeOut(
            id=auth.user.id,
            identifiant=auth.user.identifiant,
            email=auth.user.email,
            nom=auth.user.nom,
            langue=auth.user.langue,
            est_super_admin=auth.user.est_super_admin,
        ),
        hotel=_to_hotel_out(auth.hotel),
        role=auth.role,
        hotels_disponibles=[
            HotelDisponibleOut(id=h.id, nom=h.nom, slug=h.slug, role=h.role) for h in auth.hotels_disponibles
        ],
        session_id=auth.session_auth.id,
        token=raw_token,
    )


@router.post("/login", response_model=AuthMeOut)
def login(
    payload: LoginIn,
    response: Response,
    session: SessionDep,
) -> AuthMeOut:
    identifiant = payload.identifiant.strip()
    user = session.exec(select(User).where(User.identifiant == identifiant)).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Identifiant ou mot de passe incorrect")

    if not user.actif:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Compte désactivé")

    disponibles, membres_par_hotel = _resolve_hotels_disponibles(session, user)
    if not disponibles and not user.est_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Aucun hôtel actif associé à ce compte")

    settings = get_settings()
    raw_token = generer_token_session()
    now = utcnow()
    hotel_actif_id = disponibles[0].id if disponibles else None
    assert user.id is not None

    session_auth = SessionAuth(
        user_id=user.id,
        hotel_actif_id=hotel_actif_id,
        token_hash=hash_token(raw_token),
        appareil=payload.appareil[:120],
        expire_le=now + timedelta(days=settings.SESSION_DURATION_DAYS),
        cree_le=now,
    )
    session.add(session_auth)
    session.commit()
    session.refresh(session_auth)

    hotel = session.get(Hotel, hotel_actif_id) if hotel_actif_id is not None else None
    membre = membres_par_hotel.get(hotel_actif_id) if hotel_actif_id is not None else None
    role = (
        RoleHotel(str(membre.role))
        if membre is not None
        else (RoleHotel.admin if user.est_super_admin and hotel is not None else None)
    )

    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=settings.is_cookie_secure,
        max_age=settings.SESSION_DURATION_DAYS * 86400,
        path="/",
    )

    auth = AuthContext(
        user=user,
        session_auth=session_auth,
        hotel=hotel,
        membre=membre,
        role=role,
        hotels_disponibles=disponibles,
    )
    return _to_auth_me_out(auth, raw_token=raw_token)


@router.post("/logout")
def logout(
    response: Response,
    auth: AuthDep,
    session: SessionDep,
) -> dict[str, bool]:
    settings = get_settings()
    auth.session_auth.revoquee_le = utcnow()
    session.add(auth.session_auth)
    session.commit()
    response.delete_cookie(key=settings.COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me", response_model=AuthMeOut)
def me(auth: AuthDep) -> AuthMeOut:
    return _to_auth_me_out(auth)


@router.post("/hotel", response_model=AuthMeOut)
def switch_hotel(
    payload: SwitchHotelIn,
    auth: AuthDep,
    session: SessionDep,
) -> AuthMeOut:
    autorises = {h.id: h for h in auth.hotels_disponibles}
    if payload.hotel_id not in autorises:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès non autorisé à cet hôtel")

    hotel = session.get(Hotel, payload.hotel_id)
    if hotel is None or not hotel.actif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hôtel introuvable ou inactif")

    auth.session_auth.hotel_actif_id = payload.hotel_id
    session.add(auth.session_auth)
    session.commit()
    session.refresh(auth.session_auth)

    auth.hotel = hotel
    auth.role = autorises[payload.hotel_id].role
    return _to_auth_me_out(auth)


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    auth: AuthDep,
    session: SessionDep,
) -> list[SessionOut]:
    rows = session.exec(
        select(SessionAuth)
        .where(SessionAuth.user_id == auth.user.id)
        .order_by(SessionAuth.cree_le.desc())
    ).all()
    return [
        SessionOut(
            id=s.id,
            hotel_actif_id=s.hotel_actif_id,
            appareil=s.appareil,
            expire_le=s.expire_le,
            revoquee_le=s.revoquee_le,
            cree_le=s.cree_le,
            courante=s.id == auth.session_auth.id,
        )
        for s in rows
        if s.id is not None
    ]


@router.delete("/sessions/{session_id}")
def revoke_own_session(
    session_id: int,
    auth: AuthDep,
    session: SessionDep,
) -> dict[str, bool]:
    target = session.get(SessionAuth, session_id)
    if target is None or target.user_id != auth.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session introuvable")
    if target.revoquee_le is None:
        target.revoquee_le = utcnow()
        session.add(target)
        session.commit()
    return {"ok": True}
