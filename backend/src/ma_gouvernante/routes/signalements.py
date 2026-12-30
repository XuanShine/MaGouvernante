from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile
from fastapi.responses import FileResponse

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, ContexteHotel, contexte, moment_reel
from ma_gouvernante.idempotence import Rejouable
from ma_gouvernante.regles import Permission
from ma_gouvernante.services import photos
from ma_gouvernante.services import signalements as service

routeur = APIRouter(prefix="/hotels/{hotel_id}", tags=["Signalements"])


@routeur.get("/signalements")
def lister_signalements(
    ctx: ContexteHotel,
    resolu: bool | None = None,
    chambre_id: int | None = None,
    avant: int | None = None,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
) -> s.PageSignalements:
    requete = service.requete_signalements(ctx)
    if resolu is not None:
        requete = requete.where(m.Signalement.resolu_le.is_not(None) if resolu else m.Signalement.resolu_le.is_(None))
    if chambre_id is not None:
        requete = requete.where(m.Signalement.chambre_id == chambre_id)
    if avant is not None:
        requete = requete.where(m.Signalement.id < avant)
    trouves = list(ctx.db.exec(requete.order_by(m.Signalement.id.desc()).limit(limite + 1)))
    page = trouves[:limite]
    return s.PageSignalements(
        elements=service.presenter(ctx, page), suivant=page[-1].id if len(trouves) > limite else None
    )


@routeur.post("/signalements", status_code=201)
def creer_signalement(corps: s.SignalementCreation, ctx: ContexteHotel, rejouable: Rejouable) -> s.Signalement:
    if connue := rejouable.reponse_connue(corps):
        return connue
    if corps.chambre_id is not None:
        ctx.chambre(corps.chambre_id)
    signalement = service.creer(ctx, corps, chambre_id=corps.chambre_id, quand=moment_reel(corps.effectue_le))
    reponse = service.presenter(ctx, [signalement])[0]
    rejouable.retenir(reponse, 201)
    ctx.valider()
    return reponse


@routeur.get("/signalements/{signalement_id}")
def lire_signalement(signalement_id: int, ctx: ContexteHotel) -> s.Signalement:
    return service.presenter(ctx, [ctx.trouver(m.Signalement, signalement_id, "Signalement")])[0]


@routeur.patch("/signalements/{signalement_id}")
def modifier_signalement(
    signalement_id: int,
    corps: s.SignalementModification,
    ctx: Annotated[Contexte, Depends(contexte(Permission.signalements_resoudre))],
) -> s.Signalement:
    ctx.verrouiller()
    signalement = ctx.trouver(m.Signalement, signalement_id, "Signalement")
    valeurs = corps.fournis()
    resolu = valeurs.pop("resolu", None)
    if any(getattr(signalement, champ) != valeur for champ, valeur in valeurs.items()):
        signalement.sqlmodel_update(valeurs)
        service.journaliser(ctx, m.ActionHistorique.signalement_modifie, signalement)
    service.regler(ctx, signalement, resolu)
    ctx.valider()
    return service.presenter(ctx, [signalement])[0]


@routeur.post("/signalements/{signalement_id}/notes", status_code=201)
def ajouter_note(signalement_id: int, corps: s.NoteCreation, ctx: ContexteHotel, rejouable: Rejouable) -> s.Signalement:
    if connue := rejouable.reponse_connue(corps):
        return connue
    if corps.resolu is not None:
        ctx.exiger(Permission.signalements_resoudre)
    ctx.verrouiller()
    signalement = ctx.trouver(m.Signalement, signalement_id, "Signalement")
    service.noter(ctx, signalement, corps.note)
    service.regler(ctx, signalement, corps.resolu)
    reponse = service.presenter(ctx, [signalement])[0]
    rejouable.retenir(reponse, 201)
    ctx.valider()
    return reponse


@routeur.post("/signalements/{signalement_id}/photos", status_code=201)
def ajouter_photo(signalement_id: int, fichier: UploadFile, ctx: ContexteHotel, rejouable: Rejouable) -> s.Photo:
    if connue := rejouable.reponse_connue():
        return connue
    signalement = ctx.trouver(m.Signalement, signalement_id, "Signalement")
    chemin = photos.enregistrer(ctx.hotel.id, fichier.file.read(photos.TAILLE_MAX + 1))
    try:
        photo = m.Photo(hotel_id=ctx.hotel.id, signalement_id=signalement_id, chemin=chemin)
        ctx.db.add(photo)
        ctx.db.flush()
        reponse = service.presenter_photo(photo)
        rejouable.retenir(reponse, 201)
        service.journaliser(ctx, m.ActionHistorique.signalement_modifie, signalement, photo=True)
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
