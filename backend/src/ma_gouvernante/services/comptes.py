"""Créer et modifier le compte de quelqu'un d'autre."""

from typing import Any

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.erreurs import CodeErreur, Erreur
from ma_gouvernante.securite import hacher_mot_de_passe


def creer(db: Session, corps: s.CompteCreation) -> m.Utilisateur:
    """Toujours un compte neuf. Un identifiant pris ne dit pas par qui : ce peut être dans un autre hôtel."""
    identifiant = corps.identifiant.casefold()
    utilisateur = m.Utilisateur(
        identifiant=identifiant,
        nom=corps.nom,
        email=corps.email,
        mot_de_passe_hash=hacher_mot_de_passe(corps.mot_de_passe),
    )
    db.add(utilisateur)
    try:
        db.flush()
    except IntegrityError as erreur:
        detail = f"L'identifiant « {identifiant} » est déjà pris. Choisissez-en un autre"
        raise Erreur(CodeErreur.doublon, detail) from erreur
    return utilisateur


def modifier(db: Session, utilisateur: m.Utilisateur, valeurs: dict[str, Any]) -> None:
    """`valeurs` : nom, email, mot_de_passe. Un nouveau mot de passe déconnecte la personne partout."""
    valeurs = dict(valeurs)
    if mot_de_passe := valeurs.pop("mot_de_passe", None):
        utilisateur.mot_de_passe_hash = hacher_mot_de_passe(mot_de_passe)
        deconnecter(db, utilisateur.id)
    utilisateur.sqlmodel_update(valeurs)


def deconnecter(db: Session, utilisateur_id: int) -> None:
    db.exec(delete(m.SessionConnexion).where(m.SessionConnexion.utilisateur_id == utilisateur_id))
