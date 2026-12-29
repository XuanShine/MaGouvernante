from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import delete, func
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte, contexte
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide, introuvable
from ma_gouvernante.securite import hacher_mot_de_passe
from ma_gouvernante.workflow import Permission, RoleAcces

routeur = APIRouter(prefix="/hotels/{hotel_id}/membres", tags=["Équipe"])
ContexteEquipe = Annotated[Contexte, Depends(contexte(Permission.equipe_gerer))]


def _compte_modifiable(ctx: Contexte, utilisateur: m.Utilisateur) -> bool:
    """Un compte n'appartient à l'hôtel que s'il ne sert nulle part ailleurs.

    Sans cette règle, il suffirait de rattacher l'administrateur d'un autre hôtel à son équipe puis de
    changer son mot de passe pour prendre sa place.
    """
    if ctx.acteur.super_admin:
        return True
    if utilisateur.super_admin:
        return False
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
    if ctx.role != RoleAcces.admin and m.RoleMembre.admin in roles:
        raise Erreur(CodeErreur.acces_refuse, "Seul un administrateur peut gérer un administrateur")


def _charger(ctx: Contexte, membre_id: int) -> tuple[m.Membre, m.Utilisateur]:
    membre = ctx.trouver(m.Membre, membre_id, "Membre")
    utilisateur = ctx.db.get(m.Utilisateur, membre.utilisateur_id)
    if utilisateur is None:
        raise introuvable("Membre")
    _proteger_admins(ctx, membre.role)
    return membre, utilisateur


def _deconnecter(ctx: Contexte, utilisateur_id: int) -> None:
    ctx.db.exec(delete(m.SessionConnexion).where(m.SessionConnexion.utilisateur_id == utilisateur_id))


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
    identifiant = corps.identifiant.casefold()
    utilisateur = ctx.db.exec(select(m.Utilisateur).where(m.Utilisateur.identifiant == identifiant)).first()

    if utilisateur is None:
        for champ in ("nom", "mot_de_passe"):
            if getattr(corps, champ) is None:
                raise champ_invalide(champ, "Obligatoire pour une nouvelle personne")
        utilisateur = m.Utilisateur(
            identifiant=identifiant,
            nom=corps.nom,
            email=corps.email,
            mot_de_passe_hash=hacher_mot_de_passe(corps.mot_de_passe),
        )
        ctx.db.add(utilisateur)
    elif corps.mot_de_passe is not None:
        raise Erreur(
            CodeErreur.doublon,
            f"L'identifiant « {identifiant} » existe déjà. Choisissez-en un autre, ou laissez le mot de passe "
            "vide pour ajouter cette personne à l'équipe",
        )

    try:
        ctx.db.flush()
        membre = m.Membre(hotel_id=ctx.hotel.id, utilisateur_id=utilisateur.id, role=corps.role)
        ctx.db.add(membre)
        ctx.valider()
    except IntegrityError as erreur:
        raise Erreur(CodeErreur.doublon, f"« {identifiant} » fait déjà partie de l'équipe") from erreur
    return _presenter(ctx, membre, utilisateur)


@routeur.patch("/{membre_id}")
def modifier_membre(membre_id: int, corps: s.MembreModification, ctx: ContexteEquipe) -> s.Membre:
    membre, utilisateur = _charger(ctx, membre_id)
    valeurs = corps.fournis()
    _proteger_admins(ctx, valeurs.get("role"))

    du_membre = {c: valeurs[c] for c in ("role", "actif") if c in valeurs}
    du_compte = {c: valeurs[c] for c in ("nom", "email") if c in valeurs}
    if (du_compte or "mot_de_passe" in valeurs) and not _compte_modifiable(ctx, utilisateur):
        raise Erreur(
            CodeErreur.compte_partage,
            f"{utilisateur.nom} utilise aussi ce compte ailleurs. Seule la personne concernée peut le modifier",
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

    utilisateur.sqlmodel_update(du_compte)
    if "mot_de_passe" in valeurs:
        utilisateur.mot_de_passe_hash = hacher_mot_de_passe(corps.mot_de_passe)
        _deconnecter(ctx, utilisateur.id)
    ctx.valider()
    return _presenter(ctx, membre, utilisateur)


@routeur.delete("/{membre_id}/sessions", status_code=204)
def deconnecter_membre(membre_id: int, ctx: ContexteEquipe) -> None:
    _membre, utilisateur = _charger(ctx, membre_id)
    _deconnecter(ctx, utilisateur.id)
    ctx.valider()
