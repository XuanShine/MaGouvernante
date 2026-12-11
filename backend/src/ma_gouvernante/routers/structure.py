from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ma_gouvernante.deps import AdminGouvDep, HotelAuthDep, SessionDep
from ma_gouvernante.models import Chambre, Etage, FicheChambreJour, StatutMenage, utcnow
from ma_gouvernante.schemas import (
    ChambreCreateIn,
    ChambreOut,
    ChambreUpdateIn,
    EtageCreateIn,
    EtageOut,
    EtageUpdateIn,
)
from ma_gouvernante.workflow import date_jour_hotel

router = APIRouter(tags=["structure"])


def _to_etage_out(etage: Etage) -> EtageOut:
    assert etage.id is not None
    return EtageOut(
        id=etage.id,
        hotel_id=etage.hotel_id,
        numero=etage.numero,
        libelle=etage.libelle,
        ordre=etage.ordre,
    )


def _to_chambre_out(chambre: Chambre) -> ChambreOut:
    assert chambre.id is not None
    return ChambreOut(
        id=chambre.id,
        hotel_id=chambre.hotel_id,
        etage_id=chambre.etage_id,
        external_id=chambre.external_id,
        nom=chambre.nom,
        position=chambre.position,
        type_chambre=chambre.type_chambre,
        configuration_lits=chambre.configuration_lits,
        capacite_personnes=chambre.capacite_personnes,
        equipements=chambre.equipements or [],
        notes_permanentes=chambre.notes_permanentes,
        duree_estimee_recouche_min=chambre.duree_estimee_recouche_min,
        duree_estimee_depart_min=chambre.duree_estimee_depart_min,
        statut_courant=StatutMenage(str(chambre.statut_courant)),
        hors_service=chambre.hors_service,
        statut_modifie_le=chambre.statut_modifie_le,
        active=chambre.active,
    )


@router.get("/api/etages", response_model=list[EtageOut])
def list_etages(
    auth: HotelAuthDep,
    session: SessionDep,
) -> list[EtageOut]:
    assert auth.hotel is not None
    etages = session.exec(
        select(Etage).where(Etage.hotel_id == auth.hotel.id).order_by(Etage.ordre, Etage.numero)
    ).all()
    return [_to_etage_out(e) for e in etages]


@router.post("/api/etages", response_model=EtageOut, status_code=status.HTTP_201_CREATED)
def create_etage(
    payload: EtageCreateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> EtageOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    existant = session.exec(
        select(Etage).where(Etage.hotel_id == auth.hotel.id, Etage.numero == payload.numero)
    ).first()
    if existant is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ce numéro d'étage existe déjà")

    etage = Etage(
        hotel_id=auth.hotel.id,
        numero=payload.numero,
        libelle=payload.libelle.strip(),
        ordre=payload.ordre,
    )
    session.add(etage)
    session.commit()
    session.refresh(etage)
    return _to_etage_out(etage)


@router.patch("/api/etages/{etage_id}", response_model=EtageOut)
def update_etage(
    etage_id: int,
    payload: EtageUpdateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> EtageOut:
    assert auth.hotel is not None
    etage = session.get(Etage, etage_id)
    if etage is None or etage.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Étage introuvable")

    if payload.numero is not None and payload.numero != etage.numero:
        autre = session.exec(
            select(Etage).where(Etage.hotel_id == auth.hotel.id, Etage.numero == payload.numero)
        ).first()
        if autre is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ce numéro d'étage existe déjà")
        etage.numero = payload.numero
    if payload.libelle is not None:
        etage.libelle = payload.libelle.strip()
    if payload.ordre is not None:
        etage.ordre = payload.ordre

    session.add(etage)
    session.commit()
    session.refresh(etage)
    return _to_etage_out(etage)


@router.delete("/api/etages/{etage_id}")
def delete_etage(
    etage_id: int,
    auth: AdminGouvDep,
    session: SessionDep,
) -> dict[str, bool]:
    assert auth.hotel is not None
    etage = session.get(Etage, etage_id)
    if etage is None or etage.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Étage introuvable")

    session.delete(etage)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Impossible de supprimer un étage qui contient des chambres",
        ) from exc
    return {"ok": True}


@router.get("/api/chambres", response_model=list[ChambreOut])
def list_chambres(
    auth: HotelAuthDep,
    session: SessionDep,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[ChambreOut]:
    assert auth.hotel is not None
    stmt = select(Chambre).where(Chambre.hotel_id == auth.hotel.id)
    if not include_inactive:
        stmt = stmt.where(Chambre.active.is_(True))
    chambres = session.exec(stmt.order_by(Chambre.etage_id, Chambre.position, Chambre.nom)).all()
    return [_to_chambre_out(c) for c in chambres]


@router.post("/api/chambres", response_model=ChambreOut, status_code=status.HTTP_201_CREATED)
def create_chambre(
    payload: ChambreCreateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> ChambreOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    etage = session.get(Etage, payload.etage_id)
    if etage is None or etage.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Étage introuvable dans cet hôtel")

    nom = payload.nom.strip()
    existant = session.exec(
        select(Chambre).where(Chambre.hotel_id == auth.hotel.id, Chambre.nom == nom)
    ).first()
    if existant is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Une chambre porte déjà ce nom")

    now = utcnow()
    chambre = Chambre(
        hotel_id=auth.hotel.id,
        etage_id=payload.etage_id,
        nom=nom,
        position=payload.position,
        external_id=payload.external_id.strip() if payload.external_id else None,
        type_chambre=payload.type_chambre,
        configuration_lits=payload.configuration_lits,
        capacite_personnes=payload.capacite_personnes,
        equipements=[e.strip() for e in payload.equipements if e.strip()],
        notes_permanentes=payload.notes_permanentes,
        duree_estimee_recouche_min=payload.duree_estimee_recouche_min,
        duree_estimee_depart_min=payload.duree_estimee_depart_min,
        statut_modifie_le=now,
        cree_le=now,
        modifie_le=now,
    )
    session.add(chambre)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Conflit d'identifiant ou de nom") from exc
    session.refresh(chambre)
    return _to_chambre_out(chambre)


@router.patch("/api/chambres/{chambre_id}", response_model=ChambreOut)
def update_chambre(
    chambre_id: int,
    payload: ChambreUpdateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> ChambreOut:
    assert auth.hotel is not None
    chambre = session.get(Chambre, chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    if payload.etage_id is not None:
        etage = session.get(Etage, payload.etage_id)
        if etage is None or etage.hotel_id != auth.hotel.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Étage introuvable")
        chambre.etage_id = payload.etage_id

    if payload.nom is not None:
        nom = payload.nom.strip()
        if nom != chambre.nom:
            autre = session.exec(
                select(Chambre).where(Chambre.hotel_id == auth.hotel.id, Chambre.nom == nom)
            ).first()
            if autre is not None:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Une chambre porte déjà ce nom")
            chambre.nom = nom

    for champ in (
        "position",
        "external_id",
        "type_chambre",
        "configuration_lits",
        "capacite_personnes",
        "notes_permanentes",
        "duree_estimee_recouche_min",
        "duree_estimee_depart_min",
        "active",
    ):
        val = getattr(payload, champ)
        if val is not None:
            setattr(chambre, champ, val)

    if payload.equipements is not None:
        chambre.equipements = [e.strip() for e in payload.equipements if e.strip()]

    now = utcnow()
    if payload.hors_service is not None and payload.hors_service != chambre.hors_service:
        chambre.hors_service = payload.hors_service
        nouveau_statut = StatutMenage.hors_service if payload.hors_service else StatutMenage.a_faire
        chambre.statut_courant = nouveau_statut
        chambre.statut_modifie_le = now
        fiche_jour = session.exec(
            select(FicheChambreJour).where(
                FicheChambreJour.chambre_id == chambre.id,
                FicheChambreJour.date_jour == date_jour_hotel(auth.hotel),
            )
        ).first()
        if fiche_jour is not None:
            fiche_jour.statut_menage = nouveau_statut
            fiche_jour.statut_modifie_le = now
            session.add(fiche_jour)

    chambre.modifie_le = now
    session.add(chambre)
    session.commit()
    session.refresh(chambre)
    return _to_chambre_out(chambre)


@router.delete("/api/chambres/{chambre_id}")
def archive_chambre(
    chambre_id: int,
    auth: AdminGouvDep,
    session: SessionDep,
) -> dict[str, bool]:
    assert auth.hotel is not None
    chambre = session.get(Chambre, chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")
    chambre.active = False
    chambre.modifie_le = utcnow()
    session.add(chambre)
    session.commit()
    return {"ok": True}
