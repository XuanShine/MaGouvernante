from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from ma_gouvernante.config import get_settings
from ma_gouvernante.deps import HotelAuthDep, IncidentManagerDep, SessionDep
from ma_gouvernante.media import sauvegarder_photo_incident
from ma_gouvernante.models import (
    Chambre,
    FicheChambreJour,
    GraviteIncident,
    HistoriqueAction,
    Incident,
    PhotoIncident,
    StatutIncident,
    StatutMenage,
    TypeAction,
    utcnow,
)
from ma_gouvernante.realtime import hub
from ma_gouvernante.schemas import IncidentCreateIn, IncidentOut, IncidentUpdateIn, PhotoIncidentOut
from ma_gouvernante.services import (
    charger_noms_utilisateurs,
    construire_incident_out,
    enregistrer_evenement_sortant,
    obtenir_ou_creer_fiche,
)
from ma_gouvernante.workflow import date_jour_hotel

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


def _load_incident_out(session: Session, incident: Incident, chambre_nom: str) -> IncidentOut:
    user_names = charger_noms_utilisateurs(session, {incident.signale_par_user_id, incident.resolu_par_user_id})
    return construire_incident_out(incident, chambre_nom, user_names)


@router.get("", response_model=list[IncidentOut])
def list_incidents(
    auth: HotelAuthDep,
    session: SessionDep,
    statut: Annotated[StatutIncident | None, Query()] = None,
    gravite: Annotated[GraviteIncident | None, Query()] = None,
    chambre_id: Annotated[int | None, Query()] = None,
) -> list[IncidentOut]:
    assert auth.hotel is not None and auth.hotel.id is not None
    stmt = (
        select(Incident)
        .options(selectinload(Incident.photos))
        .where(Incident.hotel_id == auth.hotel.id)
    )
    if statut is not None:
        stmt = stmt.where(Incident.statut == statut.value)
    if gravite is not None:
        stmt = stmt.where(Incident.gravite == gravite.value)
    if chambre_id is not None:
        stmt = stmt.where(Incident.chambre_id == chambre_id)

    incidents = session.exec(stmt.order_by(Incident.cree_le.desc(), Incident.id.desc())).all()
    if not incidents:
        return []

    chambre_ids = {i.chambre_id for i in incidents}
    chambres_rows = session.exec(select(Chambre.id, Chambre.nom).where(Chambre.id.in_(chambre_ids))).all()
    chambre_names = {cid: nom for cid, nom in chambres_rows if cid is not None}

    user_ids: set[int | None] = set()
    for inc in incidents:
        user_ids.add(inc.signale_par_user_id)
        user_ids.add(inc.resolu_par_user_id)
    user_names = charger_noms_utilisateurs(session, user_ids)

    return [
        construire_incident_out(inc, chambre_names.get(inc.chambre_id, "?"), user_names) for inc in incidents
    ]


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreateIn,
    auth: HotelAuthDep,
    session: SessionDep,
) -> IncidentOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    chambre = session.get(Chambre, payload.chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id or not chambre.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    jour_hotel = date_jour_hotel(auth.hotel)
    jour = payload.date_jour or jour_hotel
    fiche = obtenir_ou_creer_fiche(session, auth.hotel, chambre, jour)
    now = utcnow()

    incident = Incident(
        hotel_id=auth.hotel.id,
        chambre_id=payload.chambre_id,
        fiche_jour_id=fiche.id,
        signale_par_user_id=auth.user.id,
        categorie=payload.categorie,
        gravite=payload.gravite,
        statut=StatutIncident.ouvert,
        titre=payload.titre.strip(),
        description=payload.description.strip(),
        bloquer_chambre=payload.bloquer_chambre,
        cree_le=now,
    )
    session.add(incident)
    session.flush()
    assert incident.id is not None

    ancien_statut = str(fiche.statut_menage)
    if payload.bloquer_chambre:
        chambre.hors_service = True
        chambre.statut_courant = StatutMenage.hors_service
        chambre.statut_modifie_le = now
        session.add(chambre)

        fiche.statut_menage = StatutMenage.hors_service
        fiche.statut_modifie_le = now
        session.add(fiche)

        enregistrer_evenement_sortant(
            session,
            auth.hotel.id,
            chambre,
            "incident_bloquant_cree",
            {
                "incident_id": incident.id,
                "titre": incident.titre,
                "etat_pms": "non_pret",
            },
            cree_le=now,
        )

    session.add(
        HistoriqueAction(
            hotel_id=auth.hotel.id,
            chambre_id=payload.chambre_id,
            fiche_jour_id=fiche.id,
            user_id=auth.user.id,
            type_action=TypeAction.incident_cree,
            ancien_statut=ancien_statut if payload.bloquer_chambre else None,
            nouveau_statut=StatutMenage.hors_service.value if payload.bloquer_chambre else None,
            commentaire=incident.titre,
            cree_le=now,
        )
    )
    session.commit()

    incident_charge = session.exec(
        select(Incident).options(selectinload(Incident.photos)).where(Incident.id == incident.id)
    ).one()

    hub.publish(
        auth.hotel.id,
        {
            "type": "incident_cree",
            "incident_id": incident.id,
            "chambre_id": payload.chambre_id,
            "bloquer_chambre": payload.bloquer_chambre,
        },
    )
    return _load_incident_out(session, incident_charge, chambre.nom)


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: int,
    payload: IncidentUpdateIn,
    auth: IncidentManagerDep,
    session: SessionDep,
) -> IncidentOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    incident = session.exec(
        select(Incident).options(selectinload(Incident.photos)).where(Incident.id == incident_id)
    ).first()
    if incident is None or incident.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident introuvable")

    chambre = session.get(Chambre, incident.chambre_id)
    if chambre is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    now = utcnow()
    ancien_statut_inc = StatutIncident(str(incident.statut))

    if payload.gravite is not None:
        incident.gravite = payload.gravite
    if payload.categorie is not None:
        incident.categorie = payload.categorie
    if payload.titre is not None:
        incident.titre = payload.titre.strip()
    if payload.description is not None:
        incident.description = payload.description.strip()
    if payload.commentaire_resolution is not None:
        incident.commentaire_resolution = payload.commentaire_resolution.strip()
    if payload.statut is not None:
        incident.statut = payload.statut
        if payload.statut in (StatutIncident.resolu, StatutIncident.ignore):
            incident.resolu_le = now
            incident.resolu_par_user_id = auth.user.id
        else:
            incident.resolu_le = None
            incident.resolu_par_user_id = None

    session.add(incident)
    session.flush()

    statut_final = StatutIncident(str(incident.statut))
    doit_debloquer = payload.debloquer_chambre or (
        statut_final in (StatutIncident.resolu, StatutIncident.ignore)
        and ancien_statut_inc not in (StatutIncident.resolu, StatutIncident.ignore)
        and incident.bloquer_chambre
    )

    if doit_debloquer and chambre.hors_service:
        autre_bloquant = session.exec(
            select(Incident).where(
                Incident.chambre_id == chambre.id,
                Incident.id != incident.id,
                Incident.bloquer_chambre.is_(True),
                Incident.statut.in_([StatutIncident.ouvert.value, StatutIncident.en_cours.value]),
            )
        ).first()
        if autre_bloquant is None:
            chambre.hors_service = False
            chambre.statut_courant = StatutMenage.a_faire
            chambre.statut_modifie_le = now
            session.add(chambre)

            fiche_jour = session.exec(
                select(FicheChambreJour).where(
                    FicheChambreJour.chambre_id == chambre.id,
                    FicheChambreJour.date_jour == date_jour_hotel(auth.hotel),
                )
            ).first()
            if fiche_jour is not None and StatutMenage(str(fiche_jour.statut_menage)) == StatutMenage.hors_service:
                fiche_jour.statut_menage = StatutMenage.a_faire
                fiche_jour.statut_modifie_le = now
                session.add(fiche_jour)

            enregistrer_evenement_sortant(
                session,
                auth.hotel.id,
                chambre,
                "incident_bloquant_resolu",
                {"incident_id": incident.id, "etat_pms": "non_pret"},
                cree_le=now,
            )

    if statut_final in (StatutIncident.resolu, StatutIncident.ignore) and ancien_statut_inc != statut_final:
        session.add(
            HistoriqueAction(
                hotel_id=auth.hotel.id,
                chambre_id=incident.chambre_id,
                fiche_jour_id=incident.fiche_jour_id,
                user_id=auth.user.id,
                type_action=TypeAction.incident_resolu,
                commentaire=incident.commentaire_resolution or incident.titre,
                cree_le=now,
            )
        )

    session.commit()
    session.refresh(incident)

    hub.publish(
        auth.hotel.id,
        {"type": "incident_maj", "incident_id": incident.id, "chambre_id": incident.chambre_id},
    )
    return _load_incident_out(session, incident, chambre.nom)


@router.post("/{incident_id}/photos", response_model=PhotoIncidentOut, status_code=status.HTTP_201_CREATED)
async def upload_photo_incident(
    incident_id: int,
    file: Annotated[UploadFile, File(...)],
    auth: HotelAuthDep,
    session: SessionDep,
) -> PhotoIncidentOut:
    assert auth.hotel is not None and auth.hotel.id is not None
    incident = session.get(Incident, incident_id)
    if incident is None or incident.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident introuvable")

    settings = get_settings()
    chemin_relatif, taille = await sauvegarder_photo_incident(
        auth.hotel.id,
        incident_id,
        file,
        settings.MEDIA_DIR,
    )
    photo = PhotoIncident(
        hotel_id=auth.hotel.id,
        incident_id=incident_id,
        chemin_fichier=chemin_relatif,
        taille_octets=taille,
    )
    session.add(photo)
    session.commit()
    session.refresh(photo)
    assert photo.id is not None
    return PhotoIncidentOut(
        id=photo.id,
        url=f"/api/incidents/photos/{photo.id}",
        taille_octets=photo.taille_octets,
        cree_le=photo.cree_le,
    )


@router.get("/photos/{photo_id}")
def get_photo_incident(
    photo_id: int,
    auth: HotelAuthDep,
    session: SessionDep,
) -> FileResponse:
    assert auth.hotel is not None and auth.hotel.id is not None
    photo = session.get(PhotoIncident, photo_id)
    if photo is None or photo.hotel_id != auth.hotel.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo introuvable")

    media_root = get_settings().MEDIA_DIR.resolve()
    chemin = (media_root / Path(photo.chemin_fichier)).resolve()
    if not chemin.is_relative_to(media_root) or not chemin.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier photo introuvable")

    return FileResponse(chemin, media_type="image/webp")
