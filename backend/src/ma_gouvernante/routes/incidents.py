from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import selectinload
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, ContexteHotel, contexte, moment_reel
from ma_gouvernante.db import maintenant
from ma_gouvernante.erreurs import champ_invalide
from ma_gouvernante.idempotence import Rejouable
from ma_gouvernante.services import photos
from ma_gouvernante.services.blocage import bloquer, debloquer, incidents_bloquants, journaliser_incident
from ma_gouvernante.services.personnes import Annuaire
from ma_gouvernante.workflow import Permission

routeur = APIRouter(prefix="/hotels/{hotel_id}", tags=["Incidents"])


def _presenter_photo(ctx: Contexte, photo: m.Photo) -> s.Photo:
    return s.Photo(id=photo.id, url=f"/api/v1/hotels/{ctx.hotel.id}/photos/{photo.id}", cree_le=photo.cree_le)


def _presenter(ctx: Contexte, incidents: list[m.Incident]) -> list[s.Incident]:
    personne = Annuaire(ctx.db, (i for x in incidents for i in (x.signale_par_id, x.clos_par_id)))
    return [
        s.Incident(
            **i.model_dump(exclude={"hotel_id", "signale_par_id", "clos_par_id"}),
            emplacement=i.emplacement,
            signale_par=personne(i.signale_par_id),
            clos_par=personne(i.clos_par_id),
            photos=[_presenter_photo(ctx, p) for p in i.photos],
        )
        for i in incidents
    ]


@routeur.get("/incidents")
def lister_incidents(
    ctx: ContexteHotel,
    statut: Annotated[list[m.StatutIncident] | None, Query()] = None,
    chambre_id: int | None = None,
    avant: int | None = None,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
) -> s.PageIncidents:
    lies = (m.Incident.chambre, m.Incident.etage, m.Incident.photos)
    requete = select(m.Incident).options(*map(selectinload, lies)).where(m.Incident.hotel_id == ctx.hotel.id)
    if statut:
        requete = requete.where(m.Incident.statut.in_(statut))
    if chambre_id is not None:
        requete = requete.where(m.Incident.chambre_id == chambre_id)
    if avant is not None:
        requete = requete.where(m.Incident.id < avant)
    incidents = list(ctx.db.exec(requete.order_by(m.Incident.id.desc()).limit(limite + 1)))
    page = incidents[:limite]
    return s.PageIncidents(elements=_presenter(ctx, page), suivant=page[-1].id if len(incidents) > limite else None)


def _verifier_emplacement(ctx: Contexte, corps: s.IncidentCreation) -> None:
    if corps.chambre_id is not None:
        for champ in ("lieu", "etage_id"):
            if getattr(corps, champ) is not None:
                raise champ_invalide(champ, "Donnez une chambre ou un lieu, pas les deux")
        ctx.chambre(corps.chambre_id)
    elif corps.lieu is None:
        raise champ_invalide("lieu", "Indiquez la chambre ou le lieu de l'incident")
    elif corps.etage_id is not None:
        ctx.verifier_etage(corps.etage_id)


@routeur.post("/incidents", status_code=201)
def signaler_incident(corps: s.IncidentCreation, ctx: ContexteHotel, rejouable: Rejouable) -> s.Incident:
    if connue := rejouable.reponse_connue(corps):
        return connue
    _verifier_emplacement(ctx, corps)
    quand = moment_reel(corps.effectue_le)
    incident = m.Incident(
        hotel_id=ctx.hotel.id,
        **corps.model_dump(exclude={"effectue_le"}),
        signale_par_id=ctx.acteur.utilisateur_id,
        signale_le=quand,
    )
    ctx.db.add(incident)
    ctx.db.flush()
    journaliser_incident(ctx, m.TypeEvenement.incident_signale, incident, quand)
    if incident.bloque_chambre:
        bloquer(ctx, incident.chambre, incident.titre, par_incident=True, quand=quand)
    reponse = _presenter(ctx, [incident])[0]
    rejouable.retenir(reponse, 201)
    ctx.valider()
    return reponse


@routeur.get("/incidents/{incident_id}")
def lire_incident(incident_id: int, ctx: ContexteHotel) -> s.Incident:
    return _presenter(ctx, [ctx.trouver(m.Incident, incident_id, "Incident")])[0]


@routeur.patch("/incidents/{incident_id}")
def modifier_incident(
    incident_id: int,
    corps: s.IncidentModification,
    ctx: Annotated[Contexte, Depends(contexte(Permission.incidents_traiter))],
) -> s.Incident:
    incident = ctx.trouver(m.Incident, incident_id, "Incident")
    etait_clos, bloquait = incident.clos, incident.bloque_chambre
    quand = maintenant()
    incident.sqlmodel_update(corps.fournis())
    if incident.clos and not etait_clos:
        incident.clos_le = quand
        incident.clos_par_id = ctx.acteur.utilisateur_id
    elif not incident.clos:
        incident.clos_le = incident.clos_par_id = None
    journaliser_incident(ctx, m.TypeEvenement.incident_modifie, incident, quand)

    # La requête suivante envoie d'abord l'incident modifié en base : il ne se compte plus lui-même.
    chambre = incident.chambre
    if incident.bloque_chambre and not bloquait:
        bloquer(ctx, chambre, incident.titre, par_incident=True, quand=quand)
    elif bloquait and chambre.hors_service_par_incident and not incidents_bloquants(ctx, chambre.id):
        debloquer(ctx, chambre, quand)
    ctx.valider()
    return _presenter(ctx, [incident])[0]


@routeur.post("/incidents/{incident_id}/photos", status_code=201)
def ajouter_photo(incident_id: int, fichier: UploadFile, ctx: ContexteHotel, rejouable: Rejouable) -> s.Photo:
    if connue := rejouable.reponse_connue():
        return connue
    incident = ctx.trouver(m.Incident, incident_id, "Incident")
    chemin = photos.enregistrer(ctx.hotel.id, fichier.file.read(photos.TAILLE_MAX + 1))
    try:
        photo = m.Photo(hotel_id=ctx.hotel.id, incident_id=incident_id, chemin=chemin)
        ctx.db.add(photo)
        ctx.db.flush()
        reponse = _presenter_photo(ctx, photo)
        rejouable.retenir(reponse, 201)
        journaliser_incident(ctx, m.TypeEvenement.incident_modifie, incident, maintenant())
        ctx.valider()
    except Exception:
        photos.effacer(chemin)
        raise
    return reponse


@routeur.get(
    "/photos/{photo_id}",
    response_class=FileResponse,
    responses={200: {"content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}}}},
)
def lire_photo(photo_id: int, ctx: ContexteHotel) -> FileResponse:
    photo = ctx.trouver(m.Photo, photo_id, "Photo")
    return FileResponse(
        photos.localiser(photo.chemin),
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )
