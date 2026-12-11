from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, select

from ma_gouvernante.models import (
    CategorieMenage,
    Chambre,
    EvenementSortant,
    FicheChambreJour,
    Hotel,
    Incident,
    OrigineDonnee,
    RoleHotel,
    StatutIncident,
    StatutMenage,
    TagNfc,
    User,
    utcnow,
)
from ma_gouvernante.schemas import (
    ActionPrincipaleOut,
    FicheChambreOut,
    IncidentOut,
    PhotoIncidentOut,
    TagNfcOut,
)
from ma_gouvernante.workflow import action_principale, transitions_autorisees


def valider_fuseau(fuseau: str) -> str:
    try:
        ZoneInfo(fuseau)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Fuseau horaire invalide : {fuseau}",
        ) from exc
    return fuseau


def obtenir_ou_creer_fiche(
    session: Session,
    hotel: Hotel,
    chambre: Chambre,
    date_jour: date,
) -> FicheChambreJour:
    assert hotel.id is not None and chambre.id is not None
    fiche = session.exec(
        select(FicheChambreJour).where(
            FicheChambreJour.chambre_id == chambre.id,
            FicheChambreJour.date_jour == date_jour,
        )
    ).first()
    if fiche is not None:
        return fiche

    statut_initial = StatutMenage.hors_service if chambre.hors_service else StatutMenage.a_faire
    categorie_initiale = CategorieMenage.bloquee if chambre.hors_service else CategorieMenage.libre
    now = utcnow()
    fiche = FicheChambreJour(
        hotel_id=hotel.id,
        chambre_id=chambre.id,
        date_jour=date_jour,
        source_programme=OrigineDonnee.manuel,
        categorie=categorie_initiale,
        statut_menage=statut_initial,
        statut_modifie_le=now,
    )
    session.add(fiche)
    session.commit()
    session.refresh(fiche)
    return fiche


def assurer_fiches_jour(
    session: Session,
    hotel: Hotel,
    date_jour: date,
    chambres: list[Chambre] | None = None,
) -> dict[int, FicheChambreJour]:
    assert hotel.id is not None
    if chambres is None:
        chambres = list(
            session.exec(
                select(Chambre).where(Chambre.hotel_id == hotel.id, Chambre.active.is_(True))
            ).all()
        )

    existantes = session.exec(
        select(FicheChambreJour).where(
            FicheChambreJour.hotel_id == hotel.id,
            FicheChambreJour.date_jour == date_jour,
        )
    ).all()
    par_chambre = {f.chambre_id: f for f in existantes}

    ajoutes = False
    now = utcnow()
    for chambre in chambres:
        assert chambre.id is not None
        if chambre.id not in par_chambre:
            statut_initial = StatutMenage.hors_service if chambre.hors_service else StatutMenage.a_faire
            categorie_initiale = CategorieMenage.bloquee if chambre.hors_service else CategorieMenage.libre
            fiche = FicheChambreJour(
                hotel_id=hotel.id,
                chambre_id=chambre.id,
                date_jour=date_jour,
                source_programme=OrigineDonnee.manuel,
                categorie=categorie_initiale,
                statut_menage=statut_initial,
                statut_modifie_le=now,
            )
            session.add(fiche)
            par_chambre[chambre.id] = fiche
            ajoutes = True

    if ajoutes:
        session.commit()
        for fiche in par_chambre.values():
            session.refresh(fiche)

    return par_chambre


def charger_noms_utilisateurs(session: Session, user_ids: set[int | None]) -> dict[int, str]:
    ids = [uid for uid in user_ids if uid is not None]
    if not ids:
        return {}
    rows = session.exec(select(User.id, User.nom).where(User.id.in_(ids))).all()
    return {uid: nom for uid, nom in rows if uid is not None}


def compter_incidents_ouverts_par_chambre(session: Session, hotel_id: int) -> dict[int, int]:
    rows = session.exec(
        select(Incident.chambre_id, func.count(Incident.id))
        .where(
            Incident.hotel_id == hotel_id,
            Incident.statut.in_([StatutIncident.ouvert.value, StatutIncident.en_cours.value]),
        )
        .group_by(Incident.chambre_id)
    ).all()
    return {chambre_id: int(total) for chambre_id, total in rows}


def masquer_nom_client_si_requis(nom_client: str | None, hotel: Hotel, role: RoleHotel) -> str | None:
    if not nom_client:
        return None
    if hotel.afficher_nom_client:
        return nom_client
    if role in (RoleHotel.admin, RoleHotel.gouvernante):
        return nom_client
    return None


def construire_fiche_out(
    fiche: FicheChambreJour,
    chambre: Chambre,
    hotel: Hotel,
    role: RoleHotel,
    user_names: dict[int, str],
    incidents_ouverts_count: int,
) -> FicheChambreOut:
    assert fiche.id is not None and chambre.id is not None
    statut = StatutMenage(str(fiche.statut_menage))
    act = action_principale(role, statut, hotel.controle_gouvernante_obligatoire)
    return FicheChambreOut(
        fiche_id=fiche.id,
        chambre_id=chambre.id,
        etage_id=chambre.etage_id,
        chambre_nom=chambre.nom,
        position=chambre.position,
        type_chambre=chambre.type_chambre,
        configuration_lits=chambre.configuration_lits,
        capacite_personnes=chambre.capacite_personnes,
        hors_service=chambre.hors_service,
        date_jour=fiche.date_jour,
        source_programme=OrigineDonnee(str(fiche.source_programme)),
        categorie=CategorieMenage(str(fiche.categorie)),
        depart_fait=fiche.depart_fait,
        arrivee_faite=fiche.arrivee_faite,
        heure_check_out=fiche.heure_check_out,
        heure_check_in=fiche.heure_check_in,
        adultes=fiche.adultes,
        enfants=fiche.enfants,
        nom_client=masquer_nom_client_si_requis(fiche.nom_client, hotel, role),
        etiquettes=fiche.etiquettes or [],
        consignes_reception=fiche.consignes_reception,
        bloquee_pms=fiche.bloquee_pms,
        prioritaire=fiche.prioritaire,
        statut_menage=statut,
        assignee_user_id=fiche.assignee_user_id,
        assignee_nom=user_names.get(fiche.assignee_user_id) if fiche.assignee_user_id else None,
        notes_menage=fiche.notes_menage,
        debut_menage_le=fiche.debut_menage_le,
        fin_menage_le=fiche.fin_menage_le,
        valide_le=fiche.valide_le,
        dernier_scan_nfc_le=fiche.dernier_scan_nfc_le,
        incidents_ouverts_count=incidents_ouverts_count,
        action_principale=ActionPrincipaleOut(**act) if act else None,
        transitions_autorisees=transitions_autorisees(role, statut, hotel.controle_gouvernante_obligatoire),
    )


def construire_tag_out(tag: TagNfc, public_base_url: str, chambre_nom: str | None = None) -> TagNfcOut:
    assert tag.id is not None
    base = public_base_url.rstrip("/")
    return TagNfcOut(
        id=tag.id,
        hotel_id=tag.hotel_id,
        chambre_id=tag.chambre_id,
        chambre_nom=chambre_nom,
        token=tag.token,
        url_ndef=f"{base}/t/{tag.token}",
        uid_materiel=tag.uid_materiel,
        emplacement=tag.emplacement,
        actif=tag.actif,
        cree_le=tag.cree_le,
        dernier_scan_le=tag.dernier_scan_le,
    )


def construire_incident_out(
    incident: Incident,
    chambre_nom: str,
    user_names: dict[int, str],
) -> IncidentOut:
    assert incident.id is not None
    photos_out = [
        PhotoIncidentOut(
            id=p.id,
            url=f"/api/incidents/photos/{p.id}",
            taille_octets=p.taille_octets,
            cree_le=p.cree_le,
        )
        for p in sorted(incident.photos, key=lambda x: x.id or 0)
        if p.id is not None
    ]
    return IncidentOut(
        id=incident.id,
        hotel_id=incident.hotel_id,
        chambre_id=incident.chambre_id,
        chambre_nom=chambre_nom,
        fiche_jour_id=incident.fiche_jour_id,
        signale_par_user_id=incident.signale_par_user_id,
        signale_par_nom=user_names.get(incident.signale_par_user_id) if incident.signale_par_user_id else None,
        categorie=incident.categorie,
        gravite=incident.gravite,
        statut=incident.statut,
        titre=incident.titre,
        description=incident.description,
        bloquer_chambre=incident.bloquer_chambre,
        resolu_par_user_id=incident.resolu_par_user_id,
        resolu_par_nom=user_names.get(incident.resolu_par_user_id) if incident.resolu_par_user_id else None,
        commentaire_resolution=incident.commentaire_resolution,
        cree_le=incident.cree_le,
        resolu_le=incident.resolu_le,
        photos=photos_out,
    )


def enregistrer_evenement_sortant(
    session: Session,
    hotel_id: int,
    chambre: Chambre,
    type_evenement: str,
    payload: dict,
    cree_le: datetime | None = None,
) -> EvenementSortant:
    evt = EvenementSortant(
        hotel_id=hotel_id,
        chambre_id=chambre.id,
        external_chambre_id=chambre.external_id,
        type_evenement=type_evenement,
        payload=payload,
        cree_le=cree_le or utcnow(),
    )
    session.add(evt)
    return evt
