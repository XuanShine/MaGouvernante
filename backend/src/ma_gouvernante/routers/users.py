from fastapi import APIRouter, HTTPException, status
from sqlmodel import Session, select

from ma_gouvernante.deps import AdminGouvDep, SessionDep
from ma_gouvernante.models import MembreHotel, RoleHotel, SessionAuth, User, utcnow
from ma_gouvernante.schemas import MembreCreateIn, MembreOut, MembreUpdateIn
from ma_gouvernante.security import hash_password

router = APIRouter(prefix="/api/equipe", tags=["equipe"])


def _to_membre_out(membre: MembreHotel, user: User) -> MembreOut:
    assert membre.id is not None and user.id is not None
    return MembreOut(
        membre_id=membre.id,
        user_id=user.id,
        identifiant=user.identifiant,
        email=user.email,
        nom=user.nom,
        role=RoleHotel(str(membre.role)),
        actif=membre.actif,
        user_actif=user.actif,
        langue=user.langue,
    )


@router.get("", response_model=list[MembreOut])
def list_equipe(
    auth: AdminGouvDep,
    session: SessionDep,
) -> list[MembreOut]:
    assert auth.hotel is not None
    rows = session.exec(
        select(MembreHotel, User)
        .join(User, User.id == MembreHotel.user_id)
        .where(MembreHotel.hotel_id == auth.hotel.id)
        .order_by(User.nom)
    ).all()
    return [_to_membre_out(membre, user) for membre, user in rows]


@router.post("", response_model=MembreOut, status_code=status.HTTP_201_CREATED)
def create_membre(
    payload: MembreCreateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> MembreOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    if auth.role == RoleHotel.gouvernante and payload.role == RoleHotel.admin and not auth.user.est_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seul un administrateur peut attribuer le rôle admin",
        )

    identifiant = payload.identifiant.strip()
    user = session.exec(select(User).where(User.identifiant == identifiant)).first()
    if user is None:
        if not payload.password:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Un mot de passe est requis pour créer un nouvel utilisateur",
            )
        user = User(
            identifiant=identifiant,
            nom=payload.nom.strip(),
            email=payload.email.strip() if payload.email else None,
            password_hash=hash_password(payload.password),
            langue=payload.langue,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
    else:
        existant = session.exec(
            select(MembreHotel).where(
                MembreHotel.hotel_id == auth.hotel.id,
                MembreHotel.user_id == user.id,
            )
        ).first()
        if existant is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cet utilisateur est déjà membre de l'hôtel",
            )

    assert user.id is not None
    membre = MembreHotel(
        hotel_id=auth.hotel.id,
        user_id=user.id,
        role=payload.role,
    )
    session.add(membre)
    session.commit()
    session.refresh(membre)
    return _to_membre_out(membre, user)


@router.patch("/{membre_id}", response_model=MembreOut)
def update_membre(
    membre_id: int,
    payload: MembreUpdateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> MembreOut:
    assert auth.hotel is not None
    membre = session.get(MembreHotel, membre_id)
    if membre is None or membre.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membre introuvable")

    user = session.get(User, membre.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utilisateur introuvable")

    if auth.role == RoleHotel.gouvernante and not auth.user.est_super_admin:
        if RoleHotel(str(membre.role)) == RoleHotel.admin or payload.role == RoleHotel.admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Seul un administrateur peut modifier un compte admin",
            )

    if payload.role is not None:
        membre.role = payload.role
    if payload.actif is not None:
        membre.actif = payload.actif
        if not payload.actif:
            _revoquer_sessions_hotel(session, user.id, auth.hotel.id)

    if payload.nom is not None:
        user.nom = payload.nom.strip()
    if payload.email is not None:
        user.email = payload.email.strip() or None
    if payload.langue is not None:
        user.langue = payload.langue
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)

    session.add(membre)
    session.add(user)
    session.commit()
    session.refresh(membre)
    session.refresh(user)
    return _to_membre_out(membre, user)


def _revoquer_sessions_hotel(session: Session, user_id: int | None, hotel_id: int) -> int:
    if user_id is None:
        return 0
    sessions = session.exec(
        select(SessionAuth).where(
            SessionAuth.user_id == user_id,
            SessionAuth.revoquee_le.is_(None),
        )
    ).all()
    autres_hotels = session.exec(
        select(MembreHotel).where(
            MembreHotel.user_id == user_id,
            MembreHotel.hotel_id != hotel_id,
            MembreHotel.actif.is_(True),
        )
    ).first()
    now = utcnow()
    count = 0
    for s in sessions:
        if autres_hotels is None or s.hotel_actif_id == hotel_id or s.hotel_actif_id is None:
            s.revoquee_le = now
            session.add(s)
            count += 1
    return count


@router.post("/{membre_id}/revoquer-sessions")
def revoquer_sessions_membre(
    membre_id: int,
    auth: AdminGouvDep,
    session: SessionDep,
) -> dict[str, int]:
    assert auth.hotel is not None and auth.hotel.id is not None
    membre = session.get(MembreHotel, membre_id)
    if membre is None or membre.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membre introuvable")

    count = _revoquer_sessions_hotel(session, membre.user_id, auth.hotel.id)
    session.commit()
    return {"revoquees": count}
