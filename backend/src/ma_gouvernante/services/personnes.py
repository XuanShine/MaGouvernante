from collections.abc import Iterable

from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s


class Annuaire:
    """Noms des personnes citées dans une réponse, chargés en une seule requête."""

    def __init__(self, db: Session, ids: Iterable[int | None]) -> None:
        voulus = {i for i in ids if i is not None}
        lignes = (
            db.exec(select(m.Utilisateur.id, m.Utilisateur.nom).where(m.Utilisateur.id.in_(voulus))) if voulus else ()
        )
        self._noms = dict(iter(lignes))

    def __call__(self, utilisateur_id: int | None) -> s.Personne | None:
        nom = self._noms.get(utilisateur_id)
        return s.Personne(utilisateur_id=utilisateur_id, nom=nom) if nom is not None else None
