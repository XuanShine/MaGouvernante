from typing import Annotated

from fastapi import APIRouter, Depends

from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, PersonneCourante, contexte
from ma_gouvernante.services import pointages as service

routeur = APIRouter(prefix="/hotels/{hotel_id}/pointages", tags=["Pointage"])


@routeur.post("", status_code=201)
def pointer(
    corps: s.PointageCreation,
    acteur: PersonneCourante,
    ctx: Annotated[Contexte, Depends(contexte(presence=False))],
) -> s.Pointage:
    pointage = service.pointer(ctx, corps.type)
    ctx.valider()
    return service.presenter(pointage, acteur)
