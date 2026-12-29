"""Rejouer une requête sans refaire l'action (en-tête `Idempotency-Key`)."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ma_gouvernante.contexte import ActeurCourant
from ma_gouvernante.db import SessionDb
from ma_gouvernante.erreurs import CodeErreur, Erreur
from ma_gouvernante.modeles import RequeteIdempotente
from ma_gouvernante.securite import empreinte

DUREE_CONSERVATION_JOURS = 30


@dataclass
class Idempotence:
    db: Session
    acteur: str
    cle: str | None
    adresse: str
    _empreinte: str = ""

    def reponse_connue(self, corps: BaseModel | None = None) -> JSONResponse | None:
        """La réponse déjà donnée pour cette clé, s'il y en a une."""
        if self.cle is None:
            return None
        self._empreinte = empreinte(self.adresse + (corps.model_dump_json() if corps else ""))
        connue = self.db.exec(
            select(RequeteIdempotente).where(
                RequeteIdempotente.acteur == self.acteur, RequeteIdempotente.cle == self.cle
            )
        ).first()
        if connue is None:
            return None
        if connue.empreinte != self._empreinte:
            raise Erreur(CodeErreur.cle_idempotence_reutilisee, "Cette clé a déjà servi pour une autre requête")
        return JSONResponse(connue.reponse, status_code=connue.statut_http)

    def retenir(self, reponse: BaseModel, statut_http: int) -> None:
        """À appeler avant la validation : la réponse est enregistrée avec l'action, ou pas du tout."""
        if self.cle is None:
            return
        self.db.add(
            RequeteIdempotente(
                acteur=self.acteur,
                cle=self.cle,
                empreinte=self._empreinte,
                statut_http=statut_http,
                reponse=reponse.model_dump(mode="json"),
            )
        )
        try:
            self.db.flush()
        except IntegrityError as erreur:
            self.db.rollback()
            raise Erreur(CodeErreur.requete_en_cours, "Cette action est déjà en cours d'enregistrement") from erreur


def _idempotence(
    requete: Request,
    db: SessionDb,
    acteur: ActeurCourant,
    idempotency_key: Annotated[str | None, Header(min_length=8, max_length=100)] = None,
) -> Idempotence:
    return Idempotence(
        db=db,
        acteur=f"{acteur.nature}:{acteur.id}",
        cle=idempotency_key,
        adresse=f"{requete.method} {requete.url.path} ",
    )


Rejouable = Annotated[Idempotence, Depends(_idempotence)]
