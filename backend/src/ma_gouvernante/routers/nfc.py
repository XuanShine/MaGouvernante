from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlmodel import select

from ma_gouvernante.config import get_settings
from ma_gouvernante.deps import AdminGouvDep, HotelAuthDep, SessionDep
from ma_gouvernante.models import Chambre, HistoriqueAction, StatutMenage, TagNfc, TypeAction, utcnow
from ma_gouvernante.realtime import hub
from ma_gouvernante.schemas import TagNfcCreateIn, TagNfcOut, TagNfcResolveOut, TagNfcUpdateIn
from ma_gouvernante.security import generer_token_nfc
from ma_gouvernante.services import construire_tag_out, obtenir_ou_creer_fiche
from ma_gouvernante.workflow import date_jour_hotel

router = APIRouter(prefix="/api/nfc", tags=["nfc"])


@router.get("/tags", response_model=list[TagNfcOut])
def list_tags(
    auth: HotelAuthDep,
    session: SessionDep,
    chambre_id: Annotated[int | None, Query()] = None,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[TagNfcOut]:
    assert auth.hotel is not None
    stmt = (
        select(TagNfc, Chambre.nom)
        .join(Chambre, Chambre.id == TagNfc.chambre_id)
        .where(TagNfc.hotel_id == auth.hotel.id)
    )
    if chambre_id is not None:
        stmt = stmt.where(TagNfc.chambre_id == chambre_id)
    if not include_inactive:
        stmt = stmt.where(TagNfc.actif.is_(True))
    rows = session.exec(stmt.order_by(Chambre.nom, TagNfc.id.desc())).all()
    base_url = get_settings().PUBLIC_BASE_URL
    return [construire_tag_out(tag, base_url, chambre_nom) for tag, chambre_nom in rows]


@router.post("/chambres/{chambre_id}/tags", response_model=TagNfcOut, status_code=status.HTTP_201_CREATED)
def create_tag_for_chambre(
    chambre_id: int,
    payload: TagNfcCreateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> TagNfcOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    chambre = session.get(Chambre, chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id or not chambre.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    token = generer_token_nfc()
    while session.exec(select(TagNfc).where(TagNfc.token == token)).first() is not None:
        token = generer_token_nfc()

    tag = TagNfc(
        hotel_id=auth.hotel.id,
        chambre_id=chambre_id,
        token=token,
        uid_materiel=payload.uid_materiel.strip() if payload.uid_materiel else None,
        emplacement=payload.emplacement.strip(),
    )
    session.add(tag)
    session.commit()
    session.refresh(tag)
    return construire_tag_out(tag, get_settings().PUBLIC_BASE_URL, chambre.nom)


@router.patch("/tags/{tag_id}", response_model=TagNfcOut)
def update_tag(
    tag_id: int,
    payload: TagNfcUpdateIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> TagNfcOut:
    assert auth.hotel is not None
    tag = session.get(TagNfc, tag_id)
    if tag is None or tag.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pastille NFC introuvable")

    if payload.emplacement is not None:
        tag.emplacement = payload.emplacement.strip()
    if payload.uid_materiel is not None:
        tag.uid_materiel = payload.uid_materiel.strip() or None
    if payload.actif is not None:
        tag.actif = payload.actif

    session.add(tag)
    session.commit()
    session.refresh(tag)
    chambre = session.get(Chambre, tag.chambre_id)
    return construire_tag_out(tag, get_settings().PUBLIC_BASE_URL, chambre.nom if chambre else None)


@router.delete("/tags/{tag_id}", response_model=TagNfcOut)
def revoke_tag(
    tag_id: int,
    auth: AdminGouvDep,
    session: SessionDep,
) -> TagNfcOut:
    assert auth.hotel is not None
    tag = session.get(TagNfc, tag_id)
    if tag is None or tag.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pastille NFC introuvable")

    tag.actif = False
    session.add(tag)
    session.commit()
    session.refresh(tag)
    chambre = session.get(Chambre, tag.chambre_id)
    return construire_tag_out(tag, get_settings().PUBLIC_BASE_URL, chambre.nom if chambre else None)


@router.get("/resolve/{token}", response_model=TagNfcResolveOut)
def resolve_tag(
    token: str,
    auth: HotelAuthDep,
    session: SessionDep,
) -> TagNfcResolveOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    tag = session.exec(select(TagNfc).where(TagNfc.token == token)).first()
    if tag is None or not tag.actif or tag.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pastille NFC introuvable ou révoquée")

    chambre = session.get(Chambre, tag.chambre_id)
    if chambre is None or not chambre.active or chambre.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre associée introuvable")

    now = utcnow()
    tag.dernier_scan_le = now
    session.add(tag)

    fiche = obtenir_ou_creer_fiche(session, auth.hotel, chambre, date_jour_hotel(auth.hotel))
    fiche.dernier_scan_nfc_le = now
    session.add(fiche)

    assert chambre.id is not None and tag.id is not None
    session.add(
        HistoriqueAction(
            hotel_id=auth.hotel.id,
            chambre_id=chambre.id,
            fiche_jour_id=fiche.id,
            user_id=auth.user.id,
            type_action=TypeAction.scan_nfc,
            via_nfc=True,
            tag_nfc_id=tag.id,
            commentaire=tag.emplacement or "Scan NFC",
            cree_le=now,
        )
    )
    session.commit()

    hub.publish(
        auth.hotel.id,
        {
            "type": "scan_nfc",
            "chambre_id": chambre.id,
            "user_nom": auth.user.nom,
            "date": str(fiche.date_jour),
        },
    )

    return TagNfcResolveOut(
        tag_id=tag.id,
        chambre_id=chambre.id,
        chambre_nom=chambre.nom,
        etage_id=chambre.etage_id,
        statut_courant=StatutMenage(str(chambre.statut_courant)),
        token=tag.token,
    )
