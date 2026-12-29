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
from ma_gouvernante.contexte import Contexte, ContexteHotel, CookieRecu, PorteurRecu, identifier, role_dans_hotel
from ma_gouvernante.db import nouvelle_session
from ma_gouvernante.diffusion import diffuseur
from ma_gouvernante.services import journal

routeur = APIRouter(prefix="/hotels/{hotel_id}", tags=["Journal"])

# Le navigateur se reconnecte seul : fermer le flux revérifie régulièrement les droits.
DUREE_FLUX_S = 600
# Filet si le signal n'arrive pas, par exemple avec plusieurs processus serveur.
RELECTURE_S = 15
PAR_LECTURE = 200


@routeur.get("/evenements")
def lire_evenements(
    ctx: ContexteHotel,
    apres: Annotated[int, Query(ge=0)] = 0,
    type: Annotated[list[m.TypeEvenement] | None, Query()] = None,  # noqa: A002 (nom fixé par le contrat)
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
) -> s.PageEvenements:
    # Lu avant la page : si elle n'est pas pleine, tout ce qui précède ce curseur a été examiné.
    sommet = journal.dernier_curseur(ctx)
    evenements = journal.lire_apres(ctx.db, ctx.hotel.id, apres, limite, type)
    pleine = len(evenements) == limite
    dernier = evenements[-1].id if evenements else apres
    return s.PageEvenements(
        elements=[journal.presenter(e) for e in evenements],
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
    requete = select(m.Evenement).where(m.Evenement.hotel_id == ctx.hotel.id, m.Evenement.chambre_id == chambre_id)
    if avant is not None:
        requete = requete.where(m.Evenement.id < avant)
    evenements = list(ctx.db.exec(requete.order_by(m.Evenement.id.desc()).limit(limite + 1)))
    page = evenements[:limite]
    return s.PageHistorique(
        elements=[journal.presenter(e) for e in page], suivant=page[-1].id if len(evenements) > limite else None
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
        hotel, role = role_dans_hotel(db, acteur, hotel_id)
        # À la reconnexion, l'adresse porte toujours l'ancien `apres` : l'en-tête est plus récent.
        for curseur in (last_event_id, apres):
            if curseur is not None:
                return curseur
        return journal.dernier_curseur(Contexte(db=db, acteur=acteur, hotel=hotel, role=role))


def _lire_lot(hotel_id: int, curseur: int) -> list[s.Evenement]:
    with nouvelle_session() as db:
        return [journal.presenter(e) for e in journal.lire_apres(db, hotel_id, curseur, PAR_LECTURE)]


@routeur.get("/evenements/flux", response_class=EventSourceResponse)
async def suivre_evenements(
    hotel_id: int, curseur: Annotated[int, Depends(_position_de_depart)]
) -> AsyncIterable[ServerSentEvent]:
    fin = time.monotonic() + DUREE_FLUX_S
    with diffuseur.abonnement(hotel_id) as reveil:
        yield ServerSentEvent(comment="connecté", retry=2000)
        while time.monotonic() < fin:
            reveil.clear()
            lot = await run_in_threadpool(_lire_lot, hotel_id, curseur)
            for evenement in lot:
                curseur = evenement.id
                yield ServerSentEvent(data=evenement, id=str(curseur))
            if len(lot) < PAR_LECTURE:
                try:
                    await asyncio.wait_for(reveil.wait(), RELECTURE_S)
                except TimeoutError:
                    pass
