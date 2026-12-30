from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.config import lire_reglages
from ma_gouvernante.contexte import (
    NOM_COOKIE,
    Acteur,
    ActeurCourant,
    PersonneCourante,
    Roles,
    acces_hotels,
    dernier_pointage,
    doit_pointer,
)
from ma_gouvernante.db import SessionDb, maintenant
from ma_gouvernante.erreurs import CodeErreur, Erreur, introuvable
from ma_gouvernante.regles import permissions_de
from ma_gouvernante.securite import (
    empreinte,
    frein_connexion,
    hacher_mot_de_passe,
    nouveau_jeton_session,
    verifier_mot_de_passe,
)
from ma_gouvernante.services import pointages

routeur = APIRouter(tags=["Session"])


def _presenter_acces(db: Session, acteur: Acteur, hotel: m.Hotel, roles: Roles) -> s.AccesHotel:
    requis = doit_pointer(acteur, hotel, roles)
    dernier = dernier_pointage(db, acteur, hotel) if requis else None
    return s.AccesHotel(
        hotel=s.Hotel.model_validate(hotel),
        role=None if acteur.cle else next(iter(roles)),
        permissions=sorted(permissions_de(roles, cle_api=acteur.cle is not None)),
        pointage_requis=requis,
        dernier_pointage=dernier and pointages.presenter(dernier, acteur),
    )


def presenter_compte(db: Session, acteur: Acteur) -> s.Compte:
    utilisateur = acteur.utilisateur
    return s.Compte(
        nature=acteur.nature,
        nom=utilisateur.nom if utilisateur else acteur.nom,
        utilisateur_id=acteur.utilisateur_id,
        identifiant=utilisateur.identifiant if utilisateur else None,
        email=utilisateur.email if utilisateur else None,
        super_admin=acteur.super_admin,
        hotels=[_presenter_acces(db, acteur, hotel, roles) for hotel, roles in acces_hotels(db, acteur)],
    )


def _adresse(requete: Request) -> str:
    return requete.client.host if requete.client else ""


@routeur.post("/sessions", status_code=201)
def ouvrir_session(
    corps: s.Connexion, reponse: Response, db: SessionDb, adresse: Annotated[str, Depends(_adresse)]
) -> s.SessionOuverte:
    identifiant = corps.identifiant.casefold()
    cle = (identifiant, adresse)
    if attente := frein_connexion.attente(cle):
        raise Erreur(
            CodeErreur.trop_de_tentatives,
            f"Trop d'essais. Réessayez dans {attente // 60 + 1} min",
            entetes={"Retry-After": str(attente)},
        )

    utilisateur = db.exec(select(m.Utilisateur).where(m.Utilisateur.identifiant == identifiant)).first()
    if not verifier_mot_de_passe(corps.mot_de_passe, utilisateur.mot_de_passe_hash if utilisateur else None):
        frein_connexion.noter_echec(cle)
        raise Erreur(CodeErreur.identifiants_invalides, "Identifiant ou mot de passe incorrect")
    frein_connexion.oublier(cle)

    reglages = lire_reglages()
    duree = timedelta(days=reglages.SESSION_DURATION_DAYS)
    jeton = nouveau_jeton_session()
    session = m.SessionConnexion(
        utilisateur_id=utilisateur.id,
        jeton_hash=empreinte(jeton),
        appareil=corps.appareil,
        expire_le=maintenant() + duree,
    )
    db.add(session)
    db.commit()

    par_cookie = corps.mode == s.ModeSession.cookie
    if par_cookie:
        reponse.set_cookie(
            NOM_COOKIE,
            jeton,
            max_age=int(duree.total_seconds()),
            httponly=True,
            samesite="lax",
            secure=reglages.cookie_securise,
        )
    acteur = Acteur(nom=utilisateur.nom, utilisateur=utilisateur, session=session)
    return s.SessionOuverte(
        jeton=None if par_cookie else jeton,
        expire_le=session.expire_le,
        compte=presenter_compte(db, acteur),
    )


@routeur.get("/sessions")
def lister_sessions(db: SessionDb, acteur: PersonneCourante) -> list[s.Session]:
    sessions = db.exec(
        select(m.SessionConnexion)
        .where(m.SessionConnexion.utilisateur_id == acteur.id, m.SessionConnexion.expire_le > maintenant())
        .order_by(m.SessionConnexion.cree_le.desc())
    )
    return [s.Session(**x.model_dump(), courante=x.id == acteur.session.id) for x in sessions]


@routeur.delete("/sessions/courante", status_code=204)
def fermer_session_courante(reponse: Response, db: SessionDb, acteur: PersonneCourante) -> None:
    db.delete(acteur.session)
    db.commit()
    reponse.delete_cookie(NOM_COOKIE)


@routeur.delete("/sessions/{session_id}", status_code=204)
def fermer_session(session_id: int, db: SessionDb, acteur: PersonneCourante) -> None:
    session = db.get(m.SessionConnexion, session_id)
    if session is None or session.utilisateur_id != acteur.id:
        raise introuvable("Session")
    db.delete(session)
    db.commit()


@routeur.get("/moi")
def lire_compte(db: SessionDb, acteur: ActeurCourant) -> s.Compte:
    return presenter_compte(db, acteur)


@routeur.patch("/moi")
def modifier_compte(corps: s.CompteModification, db: SessionDb, acteur: PersonneCourante) -> s.Compte:
    acteur.utilisateur.sqlmodel_update(corps.fournis())
    db.commit()
    return presenter_compte(db, acteur)


@routeur.put("/moi/mot-de-passe", status_code=204)
def changer_mot_de_passe(corps: s.MotDePasseChangement, db: SessionDb, acteur: PersonneCourante) -> None:
    if not verifier_mot_de_passe(corps.actuel, acteur.utilisateur.mot_de_passe_hash):
        raise Erreur(CodeErreur.mot_de_passe_incorrect, "Le mot de passe actuel est incorrect")
    acteur.utilisateur.mot_de_passe_hash = hacher_mot_de_passe(corps.nouveau)
    for session in db.exec(
        select(m.SessionConnexion).where(
            m.SessionConnexion.utilisateur_id == acteur.id, m.SessionConnexion.id != acteur.session.id
        )
    ):
        db.delete(session)
    db.commit()
