from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, contexte
from ma_gouvernante.db import maintenant
from ma_gouvernante.erreurs import introuvable
from ma_gouvernante.regles import Permission
from ma_gouvernante.securite import empreinte, nouvelle_cle_api

routeur = APIRouter(prefix="/hotels/{hotel_id}/cles-api", tags=["Clés API"])
ContexteCles = Annotated[Contexte, Depends(contexte(Permission.cles_api_gerer))]


@routeur.get("")
def lister_cles_api(ctx: ContexteCles) -> list[s.CleApi]:
    cles = ctx.db.exec(
        select(m.CleApi)
        .where(m.CleApi.hotel_id == ctx.hotel.id, m.CleApi.revoquee_le.is_(None))
        .order_by(m.CleApi.id.desc())
    )
    return [s.CleApi.model_validate(c) for c in cles]


@routeur.post("", status_code=201)
def creer_cle_api(corps: s.CleApiCreation, ctx: ContexteCles) -> s.CleApiCreee:
    secret = nouvelle_cle_api()
    cle = m.CleApi(
        hotel_id=ctx.hotel.id,
        nom=corps.nom,
        roles=[role for role in m.RoleMembre if role in corps.roles],
        prefixe=secret[:8],
        cle_hash=empreinte(secret),
    )
    ctx.db.add(cle)
    ctx.valider()
    return s.CleApiCreee(cle=s.CleApi.model_validate(cle), secret=secret)


@routeur.delete("/{cle_id}", status_code=204)
def revoquer_cle_api(cle_id: int, ctx: ContexteCles) -> None:
    cle = ctx.trouver(m.CleApi, cle_id, "Clé")
    if cle.revoquee_le is not None:
        raise introuvable("Clé")
    cle.revoquee_le = maintenant()
    ctx.valider()
