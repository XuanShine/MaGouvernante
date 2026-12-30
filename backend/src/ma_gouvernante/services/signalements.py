from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import selectinload
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte
from ma_gouvernante.db import maintenant
from ma_gouvernante.services.personnes import Annuaire

# De quoi couvrir n'importe quel hôtel, sans qu'une liste jamais traitée n'alourdisse chaque lecture.
MAX_DANS_PROGRAMME = 500


def requete_signalements(ctx: Contexte):
    lies = (m.Signalement.chambre, m.Signalement.photos, m.Signalement.notes)
    return select(m.Signalement).options(*map(selectinload, lies)).where(m.Signalement.hotel_id == ctx.hotel.id)


def presenter_photo(photo: m.Photo) -> s.Photo:
    return s.Photo(id=photo.id, url=f"/api/v1/hotels/{photo.hotel_id}/photos/{photo.id}", cree_le=photo.cree_le)


def presenter(ctx: Contexte, signalements: Sequence[m.Signalement]) -> list[s.Signalement]:
    cites = (i for x in signalements for i in (x.auteur_id, x.resolu_par_id, *(n.auteur_id for n in x.notes)))
    personne = Annuaire(ctx.db, cites)
    return [
        s.Signalement(
            **x.model_dump(exclude={"hotel_id", "auteur_id", "resolu_par_id"}),
            chambre_nom=x.chambre.nom if x.chambre else None,
            photos=[presenter_photo(p) for p in x.photos],
            notes=[
                s.NoteSignalement(id=n.id, note=n.note, auteur=personne(n.auteur_id), cree_le=n.cree_le)
                for n in x.notes
            ],
            auteur=personne(x.auteur_id),
            resolu_par=personne(x.resolu_par_id),
        )
        for x in signalements
    ]


def a_traiter(ctx: Contexte) -> list[s.Signalement]:
    """Les urgents d'abord, puis les plus récents."""
    requete = (
        requete_signalements(ctx)
        .where(m.Signalement.resolu_le.is_(None))
        .order_by(m.Signalement.urgent.desc(), m.Signalement.id.desc())
        .limit(MAX_DANS_PROGRAMME)
    )
    return presenter(ctx, list(ctx.db.exec(requete)))


def journaliser(
    ctx: Contexte, action: m.ActionHistorique, x: m.Signalement, quand: datetime | None = None, **details
) -> None:
    ctx.journaliser(
        action, chambre_id=x.chambre_id, signalement_id=x.id, quand=quand, note=x.note, urgent=x.urgent, **details
    )


def creer(
    ctx: Contexte,
    corps: s.SignalementJoint,
    *,
    chambre_id: int | None,
    quand: datetime,
    verification: m.Verification | None = None,
) -> m.Signalement:
    signalement = m.Signalement(
        hotel_id=ctx.hotel.id,
        chambre_id=chambre_id,
        verification_id=verification.id if verification else None,
        note=corps.note,
        urgent=corps.urgent,
        auteur_id=ctx.acteur.utilisateur_id,
        cree_le=quand,
    )
    ctx.db.add(signalement)
    ctx.db.flush()
    journaliser(ctx, m.ActionHistorique.signalement_cree, signalement, quand)
    return signalement


def noter(ctx: Contexte, signalement: m.Signalement, note: str) -> None:
    signalement.notes.append(m.NoteSignalement(auteur_id=ctx.acteur.utilisateur_id, note=note))
    ctx.db.flush()
    journaliser(ctx, m.ActionHistorique.signalement_note, signalement, ajout=note)


def regler(ctx: Contexte, signalement: m.Signalement, resolu: bool | None) -> None:
    """Règle ou rouvre. Rien à faire s'il est déjà dans cet état, ou sans demande."""
    if resolu is None or resolu == (signalement.resolu_le is not None):
        return
    signalement.resolu_le = maintenant() if resolu else None
    signalement.resolu_par_id = ctx.acteur.utilisateur_id if resolu else None
    action = m.ActionHistorique.signalement_resolu if resolu else m.ActionHistorique.signalement_rouvert
    journaliser(ctx, action, signalement)
