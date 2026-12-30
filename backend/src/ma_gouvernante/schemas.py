"""Corps de requêtes et de réponses, dans le même ordre que `api/openapi.yaml`.

Un champ optionnel d'une modification vaut `NON_FOURNI` : l'absence se distingue ainsi de `null`, que
seuls les champs effaçables acceptent. On lit donc toujours ces modèles avec `model_fields_set`.
"""

import re
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Any

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

from ma_gouvernante.erreurs import CodeErreur
from ma_gouvernante.modeles import ActionHistorique, NatureAuteur, RoleMembre, TypeMenage, TypePointage
from ma_gouvernante.regles import Permission, StatutFiche

NON_FOURNI: Any = Field(default=None)


class Entree(BaseModel):
    """Refuse les champs inconnus : une faute de frappe ne passe pas en silence."""

    model_config = ConfigDict(extra="forbid")

    def fournis(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class Sortie(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _texte(maxi: int, mini: int | None = None):
    return StringConstraints(strip_whitespace=True, min_length=mini, max_length=maxi)


_vide_vers_nul = BeforeValidator(lambda v: None if isinstance(v, str) and not v.strip() else v)

Nom = Annotated[str, _texte(120, 1)]
Email = Annotated[Annotated[str, _texte(200)] | None, _vide_vers_nul]
MotDePasse = Annotated[str, StringConstraints(min_length=1, max_length=200)]
NouveauMotDePasse = Annotated[str, StringConstraints(min_length=8, max_length=200)]
Detail80 = Annotated[Annotated[str, _texte(80)] | None, _vide_vers_nul]
Reference = Annotated[str, _texte(100, 1)]
NomChambre = Annotated[str, _texte(50, 1)]
NumeroEtage = Annotated[int, Field(ge=-10, le=200)]
Minutes = Annotated[int, Field(ge=0, le=600)]
Nombre50 = Annotated[int, Field(ge=0, le=50)]
HeureFixe = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Heure = Annotated[HeureFixe | None, _vide_vers_nul]
Texte2000 = Annotated[str, _texte(2000)]


def _date_iso(valeur: Any) -> date:
    """Pydantic prendrait un nombre pour un horodatage : `/programmes/0` serait le 1er janvier 1970."""
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", valeur, re.ASCII):
            return date.fromisoformat(valeur)
    except ValueError:
        pass
    raise PydanticCustomError("date_iso", "Date attendue au format AAAA-MM-JJ")


Jour = Annotated[date, BeforeValidator(_date_iso)]


class ModeSession(StrEnum):
    cookie = "cookie"
    jeton = "jeton"


# ── Commun ──


class ErreurChamp(BaseModel):
    champ: str
    message: str


class Probleme(BaseModel):
    """Documentation seulement : les réponses d'erreur sont construites dans `erreurs.py`."""

    type: str
    title: str
    status: int
    code: CodeErreur
    detail: str
    erreurs: list[ErreurChamp] = NON_FOURNI
    contexte: dict[str, Any] = NON_FOURNI


class Sante(Sortie):
    statut: str
    version: str


class Personne(Sortie):
    utilisateur_id: int
    nom: str


# ── Session et compte ──


class Connexion(Entree):
    identifiant: Annotated[str, _texte(64, 1)]
    mot_de_passe: MotDePasse
    appareil: Annotated[str, _texte(120)] = ""
    mode: ModeSession = ModeSession.cookie


class Hotel(Sortie):
    id: int
    nom: str
    slug: str
    fuseau_horaire: str
    heure_planification: str
    roles_pointage: list[RoleMembre]
    roles_preparation: list[RoleMembre]
    roles_affectation: list[RoleMembre]
    roles_chambres: list[RoleMembre]
    actif: bool
    cree_le: datetime


class Pointage(Sortie):
    id: int
    auteur: Personne
    instant: datetime
    type: TypePointage


class PointageCreation(Entree):
    type: TypePointage


class AccesHotel(Sortie):
    hotel: Hotel
    role: RoleMembre | None
    permissions: list[Permission]
    pointage_requis: bool
    dernier_pointage: Pointage | None


class Compte(Sortie):
    nature: NatureAuteur
    nom: str
    utilisateur_id: int | None
    identifiant: str | None
    email: str | None
    super_admin: bool
    hotels: list[AccesHotel]


class SessionOuverte(Sortie):
    jeton: str | None
    expire_le: datetime
    compte: Compte


class Session(Sortie):
    id: int
    appareil: str
    cree_le: datetime
    expire_le: datetime
    courante: bool


class CompteModification(Entree):
    nom: Nom = NON_FOURNI
    email: Email = NON_FOURNI


class MotDePasseChangement(Entree):
    actuel: MotDePasse
    nouveau: NouveauMotDePasse


# ── Hôtel ──


class HotelCreation(Entree):
    nom: Nom
    slug: Annotated[str, StringConstraints(min_length=2, max_length=60, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
    fuseau_horaire: str = "Europe/Paris"


class HotelModification(Entree):
    nom: Nom = NON_FOURNI
    fuseau_horaire: str = NON_FOURNI
    heure_planification: HeureFixe = NON_FOURNI
    roles_pointage: list[RoleMembre] = NON_FOURNI
    roles_preparation: list[RoleMembre] = NON_FOURNI
    roles_affectation: list[RoleMembre] = NON_FOURNI
    roles_chambres: list[RoleMembre] = NON_FOURNI
    actif: bool = NON_FOURNI


# ── Administrateurs ──


class Administrateur(Sortie):
    utilisateur_id: int
    identifiant: str
    nom: str
    email: str | None
    hotel_ids: list[int]


class CompteCreation(Entree):
    identifiant: Annotated[str, StringConstraints(min_length=2, max_length=64, pattern=r"^\S+$")]
    nom: Nom
    email: Email = None
    mot_de_passe: NouveauMotDePasse


class AdministrateurCreation(CompteCreation):
    hotel_ids: list[int] = []


class AdministrateurModification(CompteModification):
    mot_de_passe: NouveauMotDePasse = NON_FOURNI
    hotel_ids: list[int] = NON_FOURNI


# ── Équipe ──


class Membre(Sortie):
    id: int
    utilisateur_id: int
    identifiant: str
    nom: str
    email: str | None
    role: RoleMembre
    actif: bool
    compte_modifiable: bool


class MembreCreation(CompteCreation):
    role: RoleMembre


class MembreModification(CompteModification):
    role: RoleMembre = NON_FOURNI
    actif: bool = NON_FOURNI
    mot_de_passe: NouveauMotDePasse = NON_FOURNI


# ── Clés API ──


class CleApi(Sortie):
    id: int
    nom: str
    roles: list[RoleMembre]
    prefixe: str
    cree_le: datetime
    derniere_utilisation_le: datetime | None


class CleApiCreation(Entree):
    nom: Nom
    roles: list[RoleMembre] = Field(min_length=1)


class CleApiCreee(Sortie):
    cle: CleApi
    secret: str


# ── Structure ──


class Etage(Sortie):
    id: int
    numero: int
    libelle: str


class EtageCreation(Entree):
    numero: NumeroEtage
    libelle: Annotated[str, _texte(80, 1)]


class EtageModification(Entree):
    numero: NumeroEtage = NON_FOURNI
    libelle: Annotated[str, _texte(80, 1)] = NON_FOURNI


class Chambre(Sortie):
    id: int
    etage_id: int
    reference_externe: str | None
    nom: str
    ordre: int
    type: str | None
    lits: str | None
    capacite: int | None
    equipements: list[str]
    notes: str
    duree_recouche_min: int | None
    duree_depart_min: int | None
    archivee: bool


class ChambreCreation(Entree):
    etage_id: int
    nom: NomChambre
    ordre: int = NON_FOURNI
    reference_externe: Annotated[Reference | None, _vide_vers_nul] = None
    type: Detail80 = None
    lits: Detail80 = None
    capacite: Nombre50 | None = None
    equipements: list[str] = Field(default=[], max_length=50)
    notes: Texte2000 = ""
    duree_recouche_min: Minutes | None = None
    duree_depart_min: Minutes | None = None


class ChambresCreation(Entree):
    etage_id: int
    noms: list[NomChambre] = Field(min_length=1, max_length=200)
    type: Detail80 = None
    lits: Detail80 = None
    capacite: Nombre50 | None = None
    equipements: list[str] = Field(default=[], max_length=50)
    notes: Texte2000 = ""
    duree_recouche_min: Minutes | None = None
    duree_depart_min: Minutes | None = None


class ChambreModification(Entree):
    etage_id: int = NON_FOURNI
    nom: NomChambre = NON_FOURNI
    ordre: int = NON_FOURNI
    reference_externe: Annotated[Reference | None, _vide_vers_nul] = NON_FOURNI
    type: Detail80 = NON_FOURNI
    lits: Detail80 = NON_FOURNI
    capacite: Nombre50 | None = NON_FOURNI
    equipements: Annotated[list[str], Field(max_length=50)] = NON_FOURNI
    notes: Texte2000 = NON_FOURNI
    duree_recouche_min: Minutes | None = NON_FOURNI
    duree_depart_min: Minutes | None = NON_FOURNI
    archivee: bool = NON_FOURNI


class ChambresRangement(Entree):
    chambres: list[int] = Field(max_length=1000)


class ChambreSynchronisee(Entree):
    reference_externe: Reference
    nom: NomChambre
    etage: NumeroEtage
    ordre: int = NON_FOURNI
    type: Detail80 = None


class ChambresSynchronisation(Entree):
    chambres: list[ChambreSynchronisee] = Field(max_length=1000)
    archiver_absentes: bool = False


# ── Programme ──


class Affectable(Sortie):
    utilisateur_id: int
    nom: str
    role: RoleMembre


class Menage(Sortie):
    id: int
    auteur: Personne | None
    debut: datetime
    fin: datetime | None


class Verification(Sortie):
    id: int
    auteur: Personne | None
    cree_le: datetime
    pret: bool
    note: str
    signalement_ids: list[int]


class FicheMenage(Sortie):
    id: int
    chambre_id: int
    jour: date
    type: TypeMenage
    heure_depart: str | None
    heure_arrivee: str | None
    parti: bool
    ne_pas_deranger: bool
    affectes: list[Personne]
    note: str
    statut: StatutFiche
    prete: bool | None
    menages: list[Menage]
    verifications: list[Verification]


class FicheModification(Entree):
    type: TypeMenage = NON_FOURNI
    heure_depart: Heure = NON_FOURNI
    heure_arrivee: Heure = NON_FOURNI
    parti: bool = NON_FOURNI
    ne_pas_deranger: bool = NON_FOURNI
    affecte_ids: Annotated[list[int], Field(max_length=50)] = NON_FOURNI
    note: Texte2000 = NON_FOURNI


class FichePreparee(FicheModification):
    chambre_id: int


class ProgrammePreparation(Entree):
    fiches: list[FichePreparee] = Field(default=[], max_length=1000)
    supprimer: list[int] = Field(default=[], max_length=1000)


class Affectation(Entree):
    chambre_ids: list[int] = Field(min_length=1, max_length=1000)
    ajouter: list[int] = Field(default=[], max_length=50)
    retirer: list[int] = Field(default=[], max_length=50)


# ── Ménage ──


class Geste(Entree):
    effectue_le: AwareDatetime | None = None


class SignalementJoint(Entree):
    note: Annotated[str, _texte(2000, 1)]
    urgent: bool = False


class VerificationCreation(Entree):
    pret: bool
    note: Texte2000 = ""
    signalements: list[SignalementJoint] = Field(default=[], max_length=20)
    effectue_le: AwareDatetime | None = None


class VerificationEnregistree(Sortie):
    verification: Verification
    fiche: FicheMenage


# ── Signalements ──


class Photo(Sortie):
    id: int
    url: str
    cree_le: datetime


class NoteSignalement(Sortie):
    id: int
    note: str
    auteur: Personne | None
    cree_le: datetime


class Signalement(Sortie):
    id: int
    chambre_id: int | None
    chambre_nom: str | None
    note: str
    urgent: bool
    verification_id: int | None
    photos: list[Photo]
    notes: list[NoteSignalement]
    auteur: Personne | None
    cree_le: datetime
    resolu_le: datetime | None
    resolu_par: Personne | None


class SignalementCreation(SignalementJoint):
    chambre_id: int | None = None
    effectue_le: AwareDatetime | None = None


class SignalementModification(Entree):
    resolu: bool = NON_FOURNI
    note: Annotated[str, _texte(2000, 1)] = NON_FOURNI
    urgent: bool = NON_FOURNI


class NoteCreation(Entree):
    note: Annotated[str, _texte(2000, 1)]
    resolu: bool = NON_FOURNI


class PageSignalements(Sortie):
    elements: list[Signalement]
    suivant: int | None


class Programme(Sortie):
    hotel_id: int
    jour: date
    curseur: int
    etages: list[Etage]
    chambres: list[Chambre]
    fiches: list[FicheMenage]
    affectables: list[Affectable]
    signalements: list[Signalement]


# ── Historique ──


class Auteur(Sortie):
    nature: NatureAuteur
    id: int | None
    nom: str


class LigneHistorique(Sortie):
    id: int
    action: ActionHistorique
    auteur: Auteur
    cree_le: datetime
    chambre_id: int | None
    fiche_id: int | None
    signalement_id: int | None
    details: dict[str, Any]


class SuiteHistorique(Sortie):
    elements: list[LigneHistorique]
    curseur: int


class PageHistorique(Sortie):
    elements: list[LigneHistorique]
    suivant: int | None
