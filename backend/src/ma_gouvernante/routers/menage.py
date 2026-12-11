import asyncio
import json
from collections import defaultdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from ma_gouvernante.config import get_settings
from ma_gouvernante.deps import AdminGouvDep, HotelAuthDep, SessionDep
from ma_gouvernante.models import (
    Chambre,
    Etage,
    HistoriqueAction,
    Incident,
    MembreHotel,
    RoleHotel,
    StatutIncident,
    StatutMenage,
    TagNfc,
    TypeAction,
    User,
    utcnow,
)
from ma_gouvernante.realtime import hub
from ma_gouvernante.schemas import (
    AffectationIn,
    AssigneeOptionOut,
    ChambreDetailOut,
    ChambreOut,
    EtageOut,
    EtageProgrammeOut,
    FicheChambreOut,
    FicheProgrammeIn,
    HistoriqueActionOut,
    NfcIndexItemOut,
    NoteMenageIn,
    ProgrammeJourOut,
    ProgrammeResumeOut,
    TransitionIn,
)
from ma_gouvernante.services import (
    assurer_fiches_jour,
    charger_noms_utilisateurs,
    compter_incidents_ouverts_par_chambre,
    construire_fiche_out,
    construire_incident_out,
    construire_tag_out,
    enregistrer_evenement_sortant,
    obtenir_ou_creer_fiche,
)
from ma_gouvernante.workflow import date_jour_hotel, etat_pms_depuis_statut, transitions_autorisees

router = APIRouter(tags=["menage"])

_CHAMPS_PROGRAMME = (
    "categorie",
    "depart_fait",
    "arrivee_faite",
    "heure_check_out",
    "heure_check_in",
    "adultes",
    "enfants",
    "nom_client",
    "etiquettes",
    "consignes_reception",
    "bloquee_pms",
    "prioritaire",
)


def _verifier_membre_hotel(session: Session, hotel_id: int, user_id: int) -> User:
    row = session.exec(
        select(MembreHotel, User)
        .join(User, User.id == MembreHotel.user_id)
        .where(
            MembreHotel.hotel_id == hotel_id,
            MembreHotel.user_id == user_id,
            MembreHotel.actif.is_(True),
            User.actif.is_(True),
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur introuvable dans cet hôtel",
        )
    return row[1]


@router.get("/api/menage/programme", response_model=ProgrammeJourOut)
def get_programme_jour(
    auth: HotelAuthDep,
    session: SessionDep,
    date_param: Annotated[date | None, Query(alias="date")] = None,
) -> ProgrammeJourOut:
    assert auth.hotel is not None and auth.hotel.id is not None and auth.role is not None
    jour = date_param or date_jour_hotel(auth.hotel)

    etages = session.exec(
        select(Etage).where(Etage.hotel_id == auth.hotel.id).order_by(Etage.ordre, Etage.numero)
    ).all()
    chambres = list(
        session.exec(
            select(Chambre)
            .where(Chambre.hotel_id == auth.hotel.id, Chambre.active.is_(True))
            .order_by(Chambre.position, Chambre.nom)
        ).all()
    )
    fiches_par_chambre = assurer_fiches_jour(session, auth.hotel, jour, chambres)

    membres_rows = session.exec(
        select(MembreHotel, User)
        .join(User, User.id == MembreHotel.user_id)
        .where(
            MembreHotel.hotel_id == auth.hotel.id,
            MembreHotel.actif.is_(True),
            User.actif.is_(True),
        )
        .order_by(User.nom)
    ).all()
    user_names: dict[int, str] = {}
    assignees: list[AssigneeOptionOut] = []
    for membre, user in membres_rows:
        if user.id is None:
            continue
        user_names[user.id] = user.nom
        role_m = RoleHotel(str(membre.role))
        if role_m in (RoleHotel.femme_de_menage, RoleHotel.gouvernante, RoleHotel.admin):
            assignees.append(AssigneeOptionOut(user_id=user.id, nom=user.nom, role=role_m))

    extra_ids = {f.assignee_user_id for f in fiches_par_chambre.values() if f.assignee_user_id not in user_names}
    if extra_ids:
        user_names.update(charger_noms_utilisateurs(session, extra_ids))

    incidents_par_chambre = compter_incidents_ouverts_par_chambre(session, auth.hotel.id)

    tags_actifs = session.exec(
        select(TagNfc.token, TagNfc.chambre_id)
        .join(Chambre, Chambre.id == TagNfc.chambre_id)
        .where(
            TagNfc.hotel_id == auth.hotel.id,
            TagNfc.actif.is_(True),
            Chambre.active.is_(True),
        )
    ).all()
    nfc_index = [NfcIndexItemOut(token=t, chambre_id=cid) for t, cid in tags_actifs]

    chambres_par_etage: dict[int, list[FicheChambreOut]] = defaultdict(list)
    compteurs = {
        "total": 0,
        "a_faire": 0,
        "en_cours": 0,
        "a_controler": 0,
        "pretes": 0,
        "ne_pas_deranger": 0,
        "refus_recouche": 0,
        "hors_service": 0,
        "incidents_ouverts": sum(incidents_par_chambre.values()),
    }

    for chambre in chambres:
        assert chambre.id is not None
        fiche = fiches_par_chambre[chambre.id]
        fiche_out = construire_fiche_out(
            fiche,
            chambre,
            auth.hotel,
            auth.role,
            user_names,
            incidents_par_chambre.get(chambre.id, 0),
        )
        chambres_par_etage[chambre.etage_id].append(fiche_out)

        compteurs["total"] += 1
        st = fiche_out.statut_menage
        if st == StatutMenage.prete:
            compteurs["pretes"] += 1
        else:
            compteurs[st.value] += 1

    etages_out: list[EtageProgrammeOut] = []
    for etage in etages:
        assert etage.id is not None
        liste = chambres_par_etage.get(etage.id, [])
        if not liste:
            continue
        etages_out.append(
            EtageProgrammeOut(
                etage_id=etage.id,
                numero=etage.numero,
                libelle=etage.libelle,
                ordre=etage.ordre,
                chambres=liste,
                nb_pretes=sum(1 for c in liste if c.statut_menage == StatutMenage.prete),
                nb_total=len(liste),
            )
        )

    return ProgrammeJourOut(
        date_jour=jour,
        hotel_id=auth.hotel.id,
        pilotage_pms_actif=auth.hotel.pilotage_pms_actif,
        controle_gouvernante_obligatoire=auth.hotel.controle_gouvernante_obligatoire,
        etages=etages_out,
        resume=ProgrammeResumeOut(**compteurs),
        assignees=assignees,
        nfc_index=nfc_index,
    )


@router.put("/api/menage/fiches/{chambre_id}", response_model=FicheChambreOut)
def update_fiche_programme(
    chambre_id: int,
    payload: FicheProgrammeIn,
    auth: AdminGouvDep,
    session: SessionDep,
    date_param: Annotated[date | None, Query(alias="date")] = None,
) -> FicheChambreOut:
    assert auth.hotel is not None and auth.hotel.id is not None and auth.role is not None
    chambre = session.get(Chambre, chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id or not chambre.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    jour = date_param or date_jour_hotel(auth.hotel)
    fiche = obtenir_ou_creer_fiche(session, auth.hotel, chambre, jour)

    modifs_programme = any(
        getattr(payload, champ) is not None for champ in _CHAMPS_PROGRAMME if champ in payload.model_fields_set
    )
    if auth.hotel.pilotage_pms_actif and modifs_programme:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Programme verrouillé : piloté par le PMS",
        )

    for champ in _CHAMPS_PROGRAMME:
        if champ in payload.model_fields_set:
            val = getattr(payload, champ)
            if champ == "etiquettes" and val is not None:
                fiche.etiquettes = [e.model_dump() for e in val]
            elif val is not None or champ in ("heure_check_out", "heure_check_in", "adultes", "enfants", "nom_client"):
                setattr(fiche, champ, val)

    if "notes_menage" in payload.model_fields_set and payload.notes_menage is not None:
        fiche.notes_menage = payload.notes_menage

    if "assignee_user_id" in payload.model_fields_set and payload.assignee_user_id != fiche.assignee_user_id:
        nom_assignee = None
        if payload.assignee_user_id is not None:
            assignee = _verifier_membre_hotel(session, auth.hotel.id, payload.assignee_user_id)
            nom_assignee = assignee.nom
        fiche.assignee_user_id = payload.assignee_user_id
        session.add(
            HistoriqueAction(
                hotel_id=auth.hotel.id,
                chambre_id=chambre_id,
                fiche_jour_id=fiche.id,
                user_id=auth.user.id,
                type_action=TypeAction.affectation,
                commentaire=f"Affectée à {nom_assignee}" if nom_assignee else "Affectation retirée",
            )
        )

    session.add(fiche)
    session.commit()
    session.refresh(fiche)

    hub.publish(
        auth.hotel.id,
        {"type": "programme_maj", "chambre_id": chambre_id, "date": str(jour)},
    )

    user_names = charger_noms_utilisateurs(session, {fiche.assignee_user_id})
    incidents_count = compter_incidents_ouverts_par_chambre(session, auth.hotel.id).get(chambre_id, 0)
    return construire_fiche_out(fiche, chambre, auth.hotel, auth.role, user_names, incidents_count)


@router.patch("/api/menage/fiches/{chambre_id}/note", response_model=FicheChambreOut)
def update_note_menage(
    chambre_id: int,
    payload: NoteMenageIn,
    auth: HotelAuthDep,
    session: SessionDep,
    date_param: Annotated[date | None, Query(alias="date")] = None,
) -> FicheChambreOut:
    assert auth.hotel is not None and auth.hotel.id is not None and auth.role is not None
    chambre = session.get(Chambre, chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id or not chambre.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    jour = date_param or date_jour_hotel(auth.hotel)
    fiche = obtenir_ou_creer_fiche(session, auth.hotel, chambre, jour)
    fiche.notes_menage = payload.notes_menage
    session.add(fiche)
    session.commit()
    session.refresh(fiche)

    hub.publish(
        auth.hotel.id,
        {"type": "programme_maj", "chambre_id": chambre_id, "date": str(jour)},
    )

    user_names = charger_noms_utilisateurs(session, {fiche.assignee_user_id})
    incidents_count = compter_incidents_ouverts_par_chambre(session, auth.hotel.id).get(chambre_id, 0)
    return construire_fiche_out(fiche, chambre, auth.hotel, auth.role, user_names, incidents_count)


@router.post("/api/menage/affectations")
def affecter_en_masse(
    payload: AffectationIn,
    auth: AdminGouvDep,
    session: SessionDep,
) -> dict[str, int]:
    assert auth.hotel is not None and auth.hotel.id is not None
    jour = payload.date_jour or date_jour_hotel(auth.hotel)

    nom_assignee = None
    if payload.assignee_user_id is not None:
        nom_assignee = _verifier_membre_hotel(session, auth.hotel.id, payload.assignee_user_id).nom

    stmt = select(Chambre).where(Chambre.hotel_id == auth.hotel.id, Chambre.active.is_(True))
    if payload.etage_id is not None:
        stmt = stmt.where(Chambre.etage_id == payload.etage_id)
    if payload.chambre_ids:
        stmt = stmt.where(Chambre.id.in_(payload.chambre_ids))
    if payload.etage_id is None and not payload.chambre_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Précisez chambre_ids ou etage_id",
        )

    chambres = list(session.exec(stmt).all())
    fiches = assurer_fiches_jour(session, auth.hotel, jour, chambres)
    for chambre in chambres:
        assert chambre.id is not None
        fiche = fiches[chambre.id]
        fiche.assignee_user_id = payload.assignee_user_id
        session.add(fiche)
        session.add(
            HistoriqueAction(
                hotel_id=auth.hotel.id,
                chambre_id=chambre.id,
                fiche_jour_id=fiche.id,
                user_id=auth.user.id,
                type_action=TypeAction.affectation,
                commentaire=f"Affectée à {nom_assignee}" if nom_assignee else "Affectation retirée",
            )
        )
    session.commit()

    hub.publish(auth.hotel.id, {"type": "programme_maj", "date": str(jour)})
    return {"affectees": len(chambres)}


@router.post("/api/menage/fiches/{chambre_id}/transition", response_model=FicheChambreOut)
def transition_statut(
    chambre_id: int,
    payload: TransitionIn,
    auth: HotelAuthDep,
    session: SessionDep,
    date_param: Annotated[date | None, Query(alias="date")] = None,
) -> FicheChambreOut:
    assert auth.hotel is not None and auth.hotel.id is not None and auth.role is not None
    chambre = session.get(Chambre, chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id or not chambre.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    jour_hotel = date_jour_hotel(auth.hotel)
    jour = date_param or jour_hotel
    fiche = obtenir_ou_creer_fiche(session, auth.hotel, chambre, jour)

    ancien_statut = StatutMenage(str(fiche.statut_menage))
    nouveau_statut = payload.nouveau_statut
    autorisees = transitions_autorisees(auth.role, ancien_statut, auth.hotel.controle_gouvernante_obligatoire)
    if nouveau_statut not in autorisees:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Transition {ancien_statut.value} -> {nouveau_statut.value} non autorisée pour ce rôle",
        )

    now = utcnow()
    fiche.statut_menage = nouveau_statut
    fiche.statut_modifie_le = now

    if nouveau_statut == StatutMenage.en_cours:
        if fiche.debut_menage_le is None:
            fiche.debut_menage_le = now
        fiche.valide_le = None
        fiche.valide_par_user_id = None
    elif nouveau_statut == StatutMenage.a_controler:
        fiche.fin_menage_le = now
        fiche.valide_le = None
        fiche.valide_par_user_id = None
    elif nouveau_statut == StatutMenage.prete:
        if fiche.fin_menage_le is None:
            fiche.fin_menage_le = now
        fiche.valide_le = now
        fiche.valide_par_user_id = auth.user.id
    elif nouveau_statut == StatutMenage.a_faire:
        fiche.valide_le = None
        fiche.valide_par_user_id = None
        if ancien_statut in (StatutMenage.a_controler, StatutMenage.prete):
            fiche.debut_menage_le = None
            fiche.fin_menage_le = None

    if payload.via_nfc:
        fiche.dernier_scan_nfc_le = now

    if jour == jour_hotel:
        chambre.statut_courant = nouveau_statut
        chambre.statut_modifie_le = now
        if nouveau_statut == StatutMenage.hors_service:
            chambre.hors_service = True
        elif ancien_statut == StatutMenage.hors_service:
            chambre.hors_service = False
        session.add(chambre)

    tag_nfc_id: int | None = None
    if payload.tag_token:
        tag = session.exec(
            select(TagNfc).where(
                TagNfc.token == payload.tag_token,
                TagNfc.hotel_id == auth.hotel.id,
                TagNfc.chambre_id == chambre_id,
                TagNfc.actif.is_(True),
            )
        ).first()
        if tag is not None:
            tag_nfc_id = tag.id

    type_action = (
        TypeAction.reprise_demandee
        if ancien_statut in (StatutMenage.a_controler, StatutMenage.prete)
        and nouveau_statut == StatutMenage.a_faire
        and auth.role in (RoleHotel.gouvernante, RoleHotel.admin)
        else TypeAction.changement_statut
    )

    session.add(fiche)
    session.add(
        HistoriqueAction(
            hotel_id=auth.hotel.id,
            chambre_id=chambre_id,
            fiche_jour_id=fiche.id,
            user_id=auth.user.id,
            type_action=type_action,
            ancien_statut=ancien_statut.value,
            nouveau_statut=nouveau_statut.value,
            via_nfc=payload.via_nfc,
            tag_nfc_id=tag_nfc_id,
            commentaire=payload.commentaire.strip(),
            cree_le=now,
        )
    )

    ancien_pms = etat_pms_depuis_statut(ancien_statut)
    nouveau_pms = etat_pms_depuis_statut(nouveau_statut)
    if ancien_pms != nouveau_pms:
        enregistrer_evenement_sortant(
            session,
            auth.hotel.id,
            chambre,
            "chambre_etat_change",
            {
                "etat_pms": nouveau_pms,
                "statut_menage": nouveau_statut.value,
                "date_jour": str(jour),
            },
            cree_le=now,
        )

    session.commit()
    session.refresh(fiche)

    hub.publish(
        auth.hotel.id,
        {
            "type": "statut_change",
            "chambre_id": chambre_id,
            "nouveau_statut": nouveau_statut.value,
            "user_nom": auth.user.nom,
            "date": str(jour),
        },
    )

    user_names = charger_noms_utilisateurs(session, {fiche.assignee_user_id})
    incidents_count = compter_incidents_ouverts_par_chambre(session, auth.hotel.id).get(chambre_id, 0)
    return construire_fiche_out(fiche, chambre, auth.hotel, auth.role, user_names, incidents_count)


@router.get("/api/chambres/{chambre_id}/detail", response_model=ChambreDetailOut)
def get_chambre_detail(
    chambre_id: int,
    auth: HotelAuthDep,
    session: SessionDep,
    date_param: Annotated[date | None, Query(alias="date")] = None,
) -> ChambreDetailOut:
    assert auth.hotel is not None and auth.hotel.id is not None and auth.role is not None
    chambre = session.get(Chambre, chambre_id)
    if chambre is None or chambre.hotel_id != auth.hotel.id or not chambre.active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chambre introuvable")

    etage = session.get(Etage, chambre.etage_id)
    if etage is None or etage.id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Étage introuvable")

    jour = date_param or date_jour_hotel(auth.hotel)
    fiche = obtenir_ou_creer_fiche(session, auth.hotel, chambre, jour)

    incidents = session.exec(
        select(Incident)
        .options(selectinload(Incident.photos))
        .where(
            Incident.hotel_id == auth.hotel.id,
            Incident.chambre_id == chambre_id,
            Incident.statut.in_([StatutIncident.ouvert.value, StatutIncident.en_cours.value]),
        )
        .order_by(Incident.cree_le.desc())
    ).all()

    tags = session.exec(
        select(TagNfc)
        .where(TagNfc.hotel_id == auth.hotel.id, TagNfc.chambre_id == chambre_id, TagNfc.actif.is_(True))
        .order_by(TagNfc.id.desc())
    ).all()

    historique = session.exec(
        select(HistoriqueAction)
        .where(HistoriqueAction.hotel_id == auth.hotel.id, HistoriqueAction.chambre_id == chambre_id)
        .order_by(HistoriqueAction.cree_le.desc(), HistoriqueAction.id.desc())
        .limit(20)
    ).all()

    user_ids: set[int | None] = {fiche.assignee_user_id}
    for inc in incidents:
        user_ids.add(inc.signale_par_user_id)
        user_ids.add(inc.resolu_par_user_id)
    for h in historique:
        user_ids.add(h.user_id)
    user_names = charger_noms_utilisateurs(session, user_ids)

    base_url = get_settings().PUBLIC_BASE_URL
    assert chambre.id is not None
    return ChambreDetailOut(
        chambre=ChambreOut(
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
        ),
        etage=EtageOut(
            id=etage.id,
            hotel_id=etage.hotel_id,
            numero=etage.numero,
            libelle=etage.libelle,
            ordre=etage.ordre,
        ),
        fiche=construire_fiche_out(fiche, chambre, auth.hotel, auth.role, user_names, len(incidents)),
        incidents_ouverts=[construire_incident_out(inc, chambre.nom, user_names) for inc in incidents],
        tags_nfc=[construire_tag_out(tag, base_url, chambre.nom) for tag in tags],
        historique=[
            HistoriqueActionOut(
                id=h.id,
                type_action=TypeAction(str(h.type_action)),
                user_id=h.user_id,
                user_nom=user_names.get(h.user_id) if h.user_id else None,
                ancien_statut=h.ancien_statut,
                nouveau_statut=h.nouveau_statut,
                via_nfc=h.via_nfc,
                commentaire=h.commentaire,
                cree_le=h.cree_le,
            )
            for h in historique
            if h.id is not None
        ],
    )


@router.get("/api/events/stream")
async def stream_events(
    request: Request,
    auth: HotelAuthDep,
) -> StreamingResponse:
    assert auth.hotel is not None and auth.hotel.id is not None
    hotel_id = auth.hotel.id
    queue = hub.subscribe(hotel_id)

    async def event_generator():
        try:
            yield f"data: {json.dumps({'type': 'connected', 'hotel_id': hotel_id})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            hub.unsubscribe(hotel_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
