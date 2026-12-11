from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from ma_gouvernante.deps import AdminGouvDep, HotelAuthDep, SessionDep, SuperAdminDep
from ma_gouvernante.models import Hotel
from ma_gouvernante.schemas import (
    HotelCreateIn,
    HotelOut,
    HotelParametresUpdateIn,
    HotelSuperAdminUpdateIn,
)
from ma_gouvernante.services import valider_fuseau

router = APIRouter(tags=["hotels"])


def _to_hotel_out(hotel: Hotel) -> HotelOut:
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


@router.get("/api/super-admin/hotels", response_model=list[HotelOut])
def list_hotels_super_admin(
    _auth: SuperAdminDep,
    session: SessionDep,
) -> list[HotelOut]:
    hotels = session.exec(select(Hotel).order_by(Hotel.nom)).all()
    return [_to_hotel_out(h) for h in hotels]


@router.post("/api/super-admin/hotels", response_model=HotelOut, status_code=status.HTTP_201_CREATED)
def create_hotel_super_admin(
    payload: HotelCreateIn,
    _auth: SuperAdminDep,
    session: SessionDep,
) -> HotelOut:
    valider_fuseau(payload.fuseau_horaire)
    existant = session.exec(select(Hotel).where(Hotel.slug == payload.slug)).first()
    if existant is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ce slug d'hôtel existe déjà")

    hotel = Hotel(
        nom=payload.nom.strip(),
        slug=payload.slug.strip(),
        fuseau_horaire=payload.fuseau_horaire,
        controle_gouvernante_obligatoire=payload.controle_gouvernante_obligatoire,
        afficher_nom_client=payload.afficher_nom_client,
    )
    session.add(hotel)
    session.commit()
    session.refresh(hotel)
    return _to_hotel_out(hotel)


@router.patch("/api/super-admin/hotels/{hotel_id}", response_model=HotelOut)
def update_hotel_super_admin(
    hotel_id: int,
    payload: HotelSuperAdminUpdateIn,
    _auth: SuperAdminDep,
    session: SessionDep,
) -> HotelOut:
    hotel = session.get(Hotel, hotel_id)
    if hotel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hôtel introuvable")

    if payload.nom is not None:
        hotel.nom = payload.nom.strip()
    if payload.fuseau_horaire is not None:
        hotel.fuseau_horaire = valider_fuseau(payload.fuseau_horaire)
    if payload.controle_gouvernante_obligatoire is not None:
        hotel.controle_gouvernante_obligatoire = payload.controle_gouvernante_obligatoire
    if payload.afficher_nom_client is not None:
        hotel.afficher_nom_client = payload.afficher_nom_client
    if payload.actif is not None:
        hotel.actif = payload.actif

    session.add(hotel)
    session.commit()
    session.refresh(hotel)
    return _to_hotel_out(hotel)


@router.get("/api/hotel/parametres", response_model=HotelOut)
def get_hotel_parametres(auth: HotelAuthDep) -> HotelOut:
    assert auth.hotel is not None
    return _to_hotel_out(auth.hotel)


@router.patch("/api/hotel/parametres", response_model=HotelOut)
def update_hotel_parametres(
    payload: HotelParametresUpdateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> HotelOut:
    assert auth.hotel is not None
    hotel = auth.hotel
    if payload.nom is not None:
        hotel.nom = payload.nom.strip()
    if payload.fuseau_horaire is not None:
        hotel.fuseau_horaire = valider_fuseau(payload.fuseau_horaire)
    if payload.controle_gouvernante_obligatoire is not None:
        hotel.controle_gouvernante_obligatoire = payload.controle_gouvernante_obligatoire
    if payload.afficher_nom_client is not None:
        hotel.afficher_nom_client = payload.afficher_nom_client

    session.add(hotel)
    session.commit()
    session.refresh(hotel)
    return _to_hotel_out(hotel)
