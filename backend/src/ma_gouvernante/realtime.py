import asyncio
from collections import defaultdict


class RealtimeHub:
    def __init__(self) -> None:
        self._abonnes: dict[int, set[asyncio.Queue[dict]]] = defaultdict(set)

    def subscribe(self, hotel_id: int) -> asyncio.Queue[dict]:
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=100)
        self._abonnes[hotel_id].add(queue)
        return queue

    def unsubscribe(self, hotel_id: int, queue: asyncio.Queue[dict]) -> None:
        abonnes = self._abonnes.get(hotel_id)
        if not abonnes:
            return
        abonnes.discard(queue)
        if not abonnes:
            self._abonnes.pop(hotel_id, None)

    def publish(self, hotel_id: int, event: dict) -> None:
        abonnes = list(self._abonnes.get(hotel_id, ()))
        for queue in abonnes:
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass


hub = RealtimeHub()
