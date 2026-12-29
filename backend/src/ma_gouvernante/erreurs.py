"""Toutes les erreurs sortent au format `application/problem+json` (RFC 9457)."""

import logging
from enum import StrEnum
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError
from starlette.exceptions import HTTPException

journal = logging.getLogger("ma_gouvernante")


class CodeErreur(StrEnum):
    requete_invalide = "requete_invalide"
    non_authentifie = "non_authentifie"
    identifiants_invalides = "identifiants_invalides"
    mot_de_passe_incorrect = "mot_de_passe_incorrect"
    trop_de_tentatives = "trop_de_tentatives"
    acces_refuse = "acces_refuse"
    compte_partage = "compte_partage"
    transition_interdite = "transition_interdite"
    introuvable = "introuvable"
    doublon = "doublon"
    dernier_admin = "dernier_admin"
    etage_non_vide = "etage_non_vide"
    chambre_hors_service = "chambre_hors_service"
    statut_inattendu = "statut_inattendu"
    programme_pilote = "programme_pilote"
    requete_en_cours = "requete_en_cours"
    cle_idempotence_reutilisee = "cle_idempotence_reutilisee"
    photo_invalide = "photo_invalide"
    photo_trop_lourde = "photo_trop_lourde"
    erreur_interne = "erreur_interne"


STATUTS = {
    CodeErreur.requete_invalide: 422,
    CodeErreur.non_authentifie: 401,
    CodeErreur.identifiants_invalides: 401,
    CodeErreur.mot_de_passe_incorrect: 403,
    CodeErreur.trop_de_tentatives: 429,
    CodeErreur.acces_refuse: 403,
    CodeErreur.compte_partage: 403,
    CodeErreur.transition_interdite: 403,
    CodeErreur.introuvable: 404,
    CodeErreur.doublon: 409,
    CodeErreur.dernier_admin: 409,
    CodeErreur.etage_non_vide: 409,
    CodeErreur.chambre_hors_service: 409,
    CodeErreur.statut_inattendu: 409,
    CodeErreur.programme_pilote: 409,
    CodeErreur.requete_en_cours: 409,
    CodeErreur.cle_idempotence_reutilisee: 422,
    CodeErreur.photo_invalide: 422,
    CodeErreur.photo_trop_lourde: 413,
    CodeErreur.erreur_interne: 500,
}


class Erreur(Exception):
    def __init__(self, code: CodeErreur, detail: str, *, entetes: dict[str, str] | None = None, **contexte) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.entetes = entetes
        self.contexte = contexte


def introuvable(quoi: str) -> Erreur:
    return Erreur(CodeErreur.introuvable, f"{quoi} introuvable")


def champ_invalide(champ: str, message: str) -> Erreur:
    erreur = Erreur(CodeErreur.requete_invalide, message)
    erreur.champs = [{"champ": champ, "message": message}]
    return erreur


def _probleme(statut: int, code: CodeErreur, detail: str, *, erreurs=None, contexte=None, entetes=None) -> JSONResponse:
    corps = {
        "type": "about:blank",
        "title": HTTPStatus(statut).phrase,
        "status": statut,
        "code": code.value,
        "detail": detail,
    }
    if erreurs:
        corps["erreurs"] = erreurs
    if contexte:
        corps["contexte"] = contexte
    return JSONResponse(corps, status_code=statut, headers=entetes, media_type="application/problem+json")


# Pydantic parle anglais ; ces messages arrivent sur l'écran des équipes.
_MESSAGES = {
    "missing": "Champ obligatoire",
    "extra_forbidden": "Champ inconnu",
    "string_too_short": "Au moins {min_length} caractère(s)",
    "string_too_long": "Au plus {max_length} caractères",
    "string_pattern_mismatch": "Format incorrect",
    "string_type": "Texte attendu",
    "int_type": "Nombre entier attendu",
    "int_parsing": "Nombre entier attendu",
    "bool_type": "Vrai ou faux attendu",
    "bool_parsing": "Vrai ou faux attendu",
    "greater_than_equal": "Doit être au moins {ge}",
    "less_than_equal": "Doit être au plus {le}",
    "enum": "Valeur inconnue. Attendu : {expected}",
    "timezone_aware": "Fuseau horaire manquant",
    "json_invalid": "JSON illisible",
}


def _erreur_de_champ(erreur: dict) -> dict[str, str]:
    modele = _MESSAGES.get(erreur["type"])
    message = modele.format(**erreur.get("ctx", {})) if modele else erreur["msg"]
    # Le premier élément est l'emplacement (body, query…), sans intérêt pour qui remplit un formulaire.
    champ = ".".join(str(partie) for partie in erreur["loc"][1:])
    return {"champ": champ, "message": message}


def installer(app: FastAPI) -> None:
    @app.exception_handler(Erreur)
    def _metier(_requete: Request, erreur: Erreur) -> JSONResponse:
        return _probleme(
            STATUTS[erreur.code],
            erreur.code,
            erreur.detail,
            erreurs=getattr(erreur, "champs", None),
            contexte=erreur.contexte,
            entetes=erreur.entetes,
        )

    @app.exception_handler(RequestValidationError)
    def _validation(_requete: Request, erreur: RequestValidationError) -> JSONResponse:
        champs = [_erreur_de_champ(e) for e in erreur.errors()]
        premier = champs[0]
        detail = f"{premier['champ']} : {premier['message']}" if premier["champ"] else premier["message"]
        return _probleme(422, CodeErreur.requete_invalide, detail, erreurs=champs)

    @app.exception_handler(HTTPException)
    def _http(_requete: Request, erreur: HTTPException) -> JSONResponse:
        code = CodeErreur.introuvable if erreur.status_code == 404 else CodeErreur.requete_invalide
        detail = "Adresse inconnue" if erreur.status_code == 404 else str(erreur.detail)
        return _probleme(erreur.status_code, code, detail, entetes=erreur.headers)

    # Nombre démesuré, caractère nul… : valide pour Pydantic, impossible à enregistrer.
    @app.exception_handler(OverflowError)
    @app.exception_handler(UnicodeEncodeError)
    @app.exception_handler(DataError)
    def _hors_limites(_requete: Request, erreur: Exception) -> JSONResponse:
        journal.warning("Valeur refusée par la base : %s", erreur)
        return _probleme(422, CodeErreur.requete_invalide, "Une des valeurs envoyées est hors limites")

    @app.exception_handler(Exception)
    def _interne(_requete: Request, erreur: Exception) -> JSONResponse:
        journal.exception("Erreur non prévue", exc_info=erreur)
        return _probleme(500, CodeErreur.erreur_interne, "Erreur interne du serveur")
