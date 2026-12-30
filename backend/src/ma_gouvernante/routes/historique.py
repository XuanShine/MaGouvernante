import asyncio
import time
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import (
    ContexteHotel,
    CookieRecu,
    PorteurRecu,
    exiger_presence,
    identifier,
    roles_dans_hotel,
)
from ma_gouvernante.db import nouvelle_session
from ma_gouvernante.diffusion import diffuseur
from ma_gouvernante.services import historique as service

routeur = APIRouter(prefix="/hotels/{hotel_id}", tags=["Historique"])

# Le navigateur se reconnecte seul : fermer le flux revérifie régulièrement les droits.
DUREE_FLUX_S = 600
# Filet si le signal n'arrive pas, par exemple avec plusieurs processus serveur.
RELECTURE_S = 15
PAR_LECTURE = 200


@routeur.get("/historique")
def lire_historique(
    ctx: ContexteHotel,
    apres: Annotated[int, Query(ge=0)] = 0,
    action: Annotated[list[m.ActionHistorique] | None, Query()] = None,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
) -> s.SuiteHistorique:
    # Lu avant la page : si elle n'est pas pleine, tout ce qui précède ce curseur a été examiné.
    sommet = service.dernier_curseur(ctx.db, ctx.hotel.id)
    lignes = service.lire_apres(ctx.db, ctx.hotel.id, apres, limite, action)
    pleine = len(lignes) == limite
    dernier = lignes[-1].id if lignes else apres
    return s.SuiteHistorique(
        elements=[service.presenter(x) for x in lignes],
        curseur=dernier if pleine else max(dernier, sommet, apres),
    )


@routeur.get("/chambres/{chambre_id}/historique")
def lire_historique_chambre(
    chambre_id: int,
    ctx: ContexteHotel,
    avant: int | None = None,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
) -> s.PageHistorique:
    ctx.trouver(m.Chambre, chambre_id, "Chambre")
    requete = select(m.Historique).where(m.Historique.hotel_id == ctx.hotel.id, m.Historique.chambre_id == chambre_id)
    if avant is not None:
        requete = requete.where(m.Historique.id < avant)
    lignes = list(ctx.db.exec(requete.order_by(m.Historique.id.desc()).limit(limite + 1)))
    page = lignes[:limite]
    return s.PageHistorique(
        elements=[service.presenter(x) for x in page], suivant=page[-1].id if len(lignes) > limite else None
    )


def _position_de_depart(
    hotel_id: int,
    cookie: CookieRecu,
    porteur: PorteurRecu,
    apres: Annotated[int | None, Query(ge=0)] = None,
    last_event_id: Annotated[int | None, Header()] = None,
) -> int:
    """Vérifie l'accès avec une connexion à elle : un flux ne doit pas en garder une pendant des minutes."""
    with nouvelle_session() as db:
        acteur = identifier(db, cookie, porteur)
        exiger_presence(db, acteur, *roles_dans_hotel(db, acteur, hotel_id))
        # À la reconnexion, l'adresse porte toujours l'ancien `apres` : l'en-tête est plus récent.
        for curseur in (last_event_id, apres):
            if curseur is not None:
                return curseur
        return service.dernier_curseur(db, hotel_id)


def _lire_lot(hotel_id: int, curseur: int) -> list[s.LigneHistorique]:
    with nouvelle_session() as db:
        return [service.presenter(x) for x in service.lire_apres(db, hotel_id, curseur, PAR_LECTURE)]


@routeur.get("/historique/flux", response_class=EventSourceResponse)
async def suivre_historique(
    hotel_id: int, curseur: Annotated[int, Depends(_position_de_depart)]
) -> AsyncIterable[ServerSentEvent]:
    fin = time.monotonic() + DUREE_FLUX_S
    with diffuseur.abonnement(hotel_id) as reveil:
        yield ServerSentEvent(comment="connecté", retry=2000)
        while time.monotonic() < fin:
            reveil.clear()
            lot = await run_in_threadpool(_lire_lot, hotel_id, curseur)
            for ligne in lot:
                curseur = ligne.id
                yield ServerSentEvent(data=ligne, id=str(curseur))
            if len(lot) < PAR_LECTURE:
                try:
                    await asyncio.wait_for(reveil.wait(), RELECTURE_S)
                except TimeoutError:
                    pass
