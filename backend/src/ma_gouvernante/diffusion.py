"""Réveille les flux temps réel quand l'historique d'un hôtel s'allonge.

Rien ne transite ici : chaque flux relit l'historique en base. Un réveil perdu (autre processus,
redémarrage) retarde donc un message, sans jamais le faire disparaître.
"""

import asyncio
import threading
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager


class Diffuseur:
    def __init__(self) -> None:
        self._abonnes: dict[int, set[tuple[asyncio.AbstractEventLoop, asyncio.Event]]] = defaultdict(set)
        self._verrou = threading.Lock()

    @contextmanager
    def abonnement(self, hotel_id: int) -> Iterator[asyncio.Event]:
        """À appeler depuis la boucle asyncio qui attendra l'événement."""
        abonne = (asyncio.get_running_loop(), asyncio.Event())
        with self._verrou:
            self._abonnes[hotel_id].add(abonne)
        try:
            yield abonne[1]
        finally:
            with self._verrou:
                self._abonnes[hotel_id].discard(abonne)
                if not self._abonnes[hotel_id]:
                    del self._abonnes[hotel_id]

    def signaler(self, hotel_id: int) -> None:
        """Appelable depuis n'importe quel fil : les routes synchrones tournent hors de la boucle."""
        with self._verrou:
            abonnes = list(self._abonnes.get(hotel_id, ()))
        for boucle, evenement in abonnes:
            if not boucle.is_closed():
                boucle.call_soon_threadsafe(evenement.set)


diffuseur = Diffuseur()
