from collections.abc import Iterable

from sqlalchemy import func
from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte


def dernier_curseur(ctx: Contexte) -> int:
    return ctx.db.exec(select(func.max(m.Evenement.id)).where(m.Evenement.hotel_id == ctx.hotel.id)).one() or 0


def lire_apres(
    db: Session, hotel_id: int, apres: int, limite: int, types: Iterable[m.TypeEvenement] | None = None
) -> list[m.Evenement]:
    requete = select(m.Evenement).where(m.Evenement.hotel_id == hotel_id, m.Evenement.id > apres)
    if types:
        requete = requete.where(m.Evenement.type.in_(types))
    return list(db.exec(requete.order_by(m.Evenement.id).limit(limite)))


def presenter(evenement: m.Evenement) -> s.Evenement:
    return s.Evenement(
        **evenement.model_dump(exclude={"hotel_id", "acteur_nature", "acteur_id", "acteur_nom"}),
        acteur=s.Acteur(nature=evenement.acteur_nature, id=evenement.acteur_id, nom=evenement.acteur_nom),
    )
