from collections.abc import Iterable

from sqlalchemy import func
from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s


def dernier_curseur(db: Session, hotel_id: int) -> int:
    return db.exec(select(func.max(m.Historique.id)).where(m.Historique.hotel_id == hotel_id)).one() or 0


def lire_apres(
    db: Session, hotel_id: int, apres: int, limite: int, actions: Iterable[m.ActionHistorique] | None = None
) -> list[m.Historique]:
    requete = select(m.Historique).where(m.Historique.hotel_id == hotel_id, m.Historique.id > apres)
    if actions:
        requete = requete.where(m.Historique.action.in_(actions))
    return list(db.exec(requete.order_by(m.Historique.id).limit(limite)))


def presenter(ligne: m.Historique) -> s.LigneHistorique:
    return s.LigneHistorique(
        **ligne.model_dump(exclude={"hotel_id", "auteur_nature", "auteur_id", "auteur_nom"}),
        auteur=s.Auteur(nature=ligne.auteur_nature, id=ligne.auteur_id, nom=ligne.auteur_nom),
    )
