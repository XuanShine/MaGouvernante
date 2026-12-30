"""Commandes d'administration : `python -m ma_gouvernante --help`."""

import argparse
import getpass
import sys

from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.db import nouvelle_session
from ma_gouvernante.demo import creer_demo
from ma_gouvernante.securite import hacher_mot_de_passe


def super_admin(identifiant: str, nom: str) -> None:
    """Crée le super-administrateur, ou lui redonne un mot de passe s'il existe déjà."""
    mot_de_passe = getpass.getpass("Mot de passe (8 caractères au moins) : ") if sys.stdin.isatty() else input()
    if len(mot_de_passe) < 8:
        sys.exit("Mot de passe trop court.")
    with nouvelle_session() as db:
        identifiant = identifiant.strip().casefold()
        utilisateur = db.exec(select(m.Utilisateur).where(m.Utilisateur.identifiant == identifiant)).first()
        if utilisateur is None:
            utilisateur = m.Utilisateur(identifiant=identifiant, nom=nom, mot_de_passe_hash="")
            db.add(utilisateur)
        elif db.exec(select(m.Membre.id).where(m.Membre.utilisateur_id == utilisateur.id)).first():
            sys.exit(f"« {identifiant} » travaille dans un hôtel. Le super-administrateur a un compte à part.")
        utilisateur.super_admin = True
        utilisateur.mot_de_passe_hash = hacher_mot_de_passe(mot_de_passe)
        db.commit()
    print(f"« {identifiant} » est super-administrateur.")


def demo(forcer: bool) -> None:
    if lire_reglages().APP_ENV == "prod" and not forcer:
        sys.exit("Les comptes de démonstration ont des mots de passe publics. Ajoutez --forcer si c'est voulu.")
    with nouvelle_session() as db:
        print(creer_demo(db))


def main() -> None:
    analyseur = argparse.ArgumentParser(prog="python -m ma_gouvernante")
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    c = commandes.add_parser("super-admin", help="créer le premier compte, ou changer son mot de passe")
    c.add_argument("identifiant")
    c.add_argument("--nom", default="Super-administrateur")
    c = commandes.add_parser("demo", help="créer un hôtel de démonstration")
    c.add_argument("--forcer", action="store_true", help="accepter aussi en production")
    arguments = vars(analyseur.parse_args())
    {"super-admin": super_admin, "demo": demo}[arguments.pop("commande")](**arguments)


if __name__ == "__main__":
    main()
