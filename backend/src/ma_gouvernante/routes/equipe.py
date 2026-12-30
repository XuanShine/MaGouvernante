from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, contexte
from ma_gouvernante.erreurs import CodeErreur, Erreur, introuvable
from ma_gouvernante.regles import Permission
from ma_gouvernante.services import comptes

routeur = APIRouter(prefix="/hotels/{hotel_id}/membres", tags=["Équipe"])
ContexteEquipe = Annotated[Contexte, Depends(contexte(Permission.equipe_gerer))]


def _compte_modifiable(ctx: Contexte, utilisateur: m.Utilisateur) -> bool:
    """Un compte n'appartient à l'hôtel que s'il ne sert nulle part ailleurs.

    Le super-administrateur peut confier plusieurs hôtels à un même administrateur : l'un d'eux ne doit pas
    pouvoir changer son mot de passe et entrer ainsi dans les autres.
    """
    ailleurs = ctx.db.exec(
        select(func.count()).where(m.Membre.utilisateur_id == utilisateur.id, m.Membre.hotel_id != ctx.hotel.id)
    ).one()
    return ailleurs == 0


def _presenter(ctx: Contexte, membre: m.Membre, utilisateur: m.Utilisateur) -> s.Membre:
    return s.Membre(
        id=membre.id,
        utilisateur_id=utilisateur.id,
        identifiant=utilisateur.identifiant,
        nom=utilisateur.nom,
        email=utilisateur.email,
        role=membre.role,
        actif=membre.actif,
        compte_modifiable=_compte_modifiable(ctx, utilisateur),
    )


def _proteger_admins(ctx: Contexte, *roles: m.RoleMembre | None) -> None:
    if m.RoleMembre.admin not in ctx.roles and m.RoleMembre.admin in roles:
        raise Erreur(CodeErreur.acces_refuse, "Seul un administrateur peut gérer un administrateur")


def _charger(ctx: Contexte, membre_id: int) -> tuple[m.Membre, m.Utilisateur]:
    membre = ctx.trouver(m.Membre, membre_id, "Membre")
    utilisateur = ctx.db.get(m.Utilisateur, membre.utilisateur_id)
    if utilisateur is None:
        raise introuvable("Membre")
    _proteger_admins(ctx, membre.role)
    return membre, utilisateur


@routeur.get("")
def lister_membres(ctx: ContexteEquipe) -> list[s.Membre]:
    lignes = ctx.db.exec(
        select(m.Membre, m.Utilisateur)
        .join(m.Utilisateur, m.Utilisateur.id == m.Membre.utilisateur_id)
        .where(m.Membre.hotel_id == ctx.hotel.id)
    ).all()
    return [_presenter(ctx, membre, u) for membre, u in sorted(lignes, key=lambda x: x[1].nom.casefold())]


@routeur.post("", status_code=201)
def ajouter_membre(corps: s.MembreCreation, ctx: ContexteEquipe) -> s.Membre:
    _proteger_admins(ctx, corps.role)
    utilisateur = comptes.creer(ctx.db, corps)
    membre = m.Membre(hotel_id=ctx.hotel.id, utilisateur_id=utilisateur.id, role=corps.role)
    ctx.db.add(membre)
    ctx.valider()
    return _presenter(ctx, membre, utilisateur)


@routeur.patch("/{membre_id}")
def modifier_membre(membre_id: int, corps: s.MembreModification, ctx: ContexteEquipe) -> s.Membre:
    membre, utilisateur = _charger(ctx, membre_id)
    valeurs = corps.fournis()
    _proteger_admins(ctx, valeurs.get("role"))

    du_membre = {c: valeurs[c] for c in ("role", "actif") if c in valeurs}
    du_compte = {c: valeurs[c] for c in ("nom", "email", "mot_de_passe") if c in valeurs}
    if du_compte and not _compte_modifiable(ctx, utilisateur):
        raise Erreur(
            CodeErreur.compte_partage,
            f"Seuls {utilisateur.nom} et le super-administrateur peuvent modifier ce compte",
        )

    etait_admin = membre.actif and membre.role == m.RoleMembre.admin
    membre.sqlmodel_update(du_membre)
    if etait_admin and not (membre.actif and membre.role == m.RoleMembre.admin):
        autres = ctx.db.exec(
            select(func.count()).where(
                m.Membre.hotel_id == ctx.hotel.id,
                m.Membre.id != membre.id,
                m.Membre.role == m.RoleMembre.admin,
                m.Membre.actif.is_(True),
            )
        ).one()
        if autres == 0:
            raise Erreur(CodeErreur.dernier_admin, "L'hôtel doit garder au moins un administrateur")

    comptes.modifier(ctx.db, utilisateur, du_compte)
    ctx.valider()
    return _presenter(ctx, membre, utilisateur)


@routeur.delete("/{membre_id}/sessions", status_code=204)
def deconnecter_membre(membre_id: int, ctx: ContexteEquipe) -> None:
    _membre, utilisateur = _charger(ctx, membre_id)
    comptes.deconnecter(ctx.db, utilisateur.id)
    ctx.valider()
