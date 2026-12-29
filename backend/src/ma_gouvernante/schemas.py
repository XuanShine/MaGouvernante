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
from ma_gouvernante.modeles import (
    CategorieIncident,
    CategorieMenage,
    GraviteIncident,
    NatureActeur,
    RoleMembre,
    SourceProgramme,
    StatutIncident,
    StatutMenage,
    TypeEvenement,
)
from ma_gouvernante.workflow import Permission, RoleAcces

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
Heure = Annotated[Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")] | None, _vide_vers_nul]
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


class EtatChambre(StrEnum):
    pret = "pret"
    non_pret = "non_pret"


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
    controle_obligatoire: bool
    afficher_nom_client: bool
    programme_pilote: bool
    actif: bool
    cree_le: datetime


class AccesHotel(Sortie):
    hotel: Hotel
    role: RoleAcces
    permissions: list[Permission]


class Compte(Sortie):
    nature: NatureActeur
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
    controle_obligatoire: bool = True
    afficher_nom_client: bool = False


class HotelModification(Entree):
    nom: Nom = NON_FOURNI
    fuseau_horaire: str = NON_FOURNI
    controle_obligatoire: bool = NON_FOURNI
    afficher_nom_client: bool = NON_FOURNI
    programme_pilote: bool = NON_FOURNI
    actif: bool = NON_FOURNI


class EtapeWorkflow(Sortie):
    statut: StatutMenage
    principale: StatutMenage | None
    autres: list[StatutMenage]


class Workflow(Sortie):
    controle_obligatoire: bool
    etapes: list[EtapeWorkflow]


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


class MembreCreation(Entree):
    identifiant: Annotated[str, StringConstraints(min_length=2, max_length=64, pattern=r"^\S+$")]
    role: RoleMembre
    nom: Annotated[Nom | None, _vide_vers_nul] = None
    email: Email = None
    mot_de_passe: Annotated[NouveauMotDePasse | None, _vide_vers_nul] = None


class MembreModification(Entree):
    role: RoleMembre = NON_FOURNI
    actif: bool = NON_FOURNI
    nom: Nom = NON_FOURNI
    email: Email = NON_FOURNI
    mot_de_passe: NouveauMotDePasse = NON_FOURNI


# ── Clés API ──


class CleApi(Sortie):
    id: int
    nom: str
    prefixe: str
    cree_le: datetime
    derniere_utilisation_le: datetime | None


class CleApiCreation(Entree):
    nom: Nom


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
    hors_service: bool
    hors_service_motif: str | None
    hors_service_depuis: datetime | None
    archivee: bool


class ChambreCreation(Entree):
    etage_id: int
    nom: NomChambre
    ordre: int = 0
    reference_externe: Annotated[Reference | None, _vide_vers_nul] = None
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


class ChambreSynchronisee(Entree):
    reference_externe: Reference
    nom: NomChambre
    etage: NumeroEtage
    ordre: int = 0
    type: Detail80 = None


class ChambresSynchronisation(Entree):
    chambres: list[ChambreSynchronisee] = Field(max_length=1000)
    archiver_absentes: bool = False


class HorsService(Entree):
    motif: Annotated[str, _texte(200)] = ""


# ── Pastilles ──


class Pastille(Sortie):
    id: int
    chambre_id: int
    jeton: str
    url: str
    emplacement: str
    cree_le: datetime
    dernier_scan_le: datetime | None


class PastilleCreation(Entree):
    chambre_id: int
    emplacement: Annotated[str, _texte(120)] = ""


class ScanDemande(Entree):
    jeton: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    effectue_le: AwareDatetime | None = None


class Scan(Sortie):
    hotel_id: int
    chambre_id: int
    chambre_nom: str
    jour: date


# ── Programme ──


class Affectable(Sortie):
    utilisateur_id: int
    nom: str
    role: RoleMembre


class Etiquette(Entree):
    nom: Annotated[str, _texte(40, 1)]
    couleur: Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")] = "#1d3557"


class Fiche(Sortie):
    chambre_id: int
    jour: date
    categorie: CategorieMenage
    depart_fait: bool
    arrivee_faite: bool
    heure_depart: str | None
    heure_arrivee: str | None
    adultes: int | None
    enfants: int | None
    nom_client: str | None
    etiquettes: list[Etiquette]
    consignes: str
    prioritaire: bool
    source: SourceProgramme
    statut: StatutMenage
    statut_depuis: datetime | None
    etat: EtatChambre
    affectee_a: Personne | None
    note: str
    debut_le: datetime | None
    fin_le: datetime | None
    controle_le: datetime | None
    controle_par: Personne | None
    dernier_scan_le: datetime | None
    incidents_ouverts: int


class Programme(Sortie):
    hotel_id: int
    jour: date
    curseur: int
    etages: list[Etage]
    chambres: list[Chambre]
    fiches: list[Fiche]
    affectables: list[Affectable]


class FicheModification(Entree):
    categorie: CategorieMenage = NON_FOURNI
    depart_fait: bool = NON_FOURNI
    arrivee_faite: bool = NON_FOURNI
    heure_depart: Heure = NON_FOURNI
    heure_arrivee: Heure = NON_FOURNI
    adultes: Nombre50 | None = NON_FOURNI
    enfants: Nombre50 | None = NON_FOURNI
    nom_client: Annotated[Annotated[str, _texte(200)] | None, _vide_vers_nul] = NON_FOURNI
    etiquettes: Annotated[list[Etiquette], Field(max_length=20)] = NON_FOURNI
    consignes: Texte2000 = NON_FOURNI
    prioritaire: bool = NON_FOURNI
    affectee_a_id: int | None = NON_FOURNI
    note: Texte2000 = NON_FOURNI


class FicheProgramme(Entree):
    chambre_id: int
    categorie: CategorieMenage
    depart_fait: bool = False
    arrivee_faite: bool = False
    heure_depart: Heure = None
    heure_arrivee: Heure = None
    adultes: Nombre50 | None = None
    enfants: Nombre50 | None = None
    nom_client: Annotated[Annotated[str, _texte(200)] | None, _vide_vers_nul] = None
    etiquettes: list[Etiquette] = Field(default=[], max_length=20)
    consignes: Texte2000 = ""
    prioritaire: bool = False


class ProgrammeRemplacement(Entree):
    fiches: list[FicheProgramme] = Field(max_length=1000)


class Affectation(Entree):
    chambre_ids: list[int] = Field(min_length=1, max_length=1000)
    affectee_a_id: int | None


class Transition(Entree):
    vers: StatutMenage
    depuis: StatutMenage | None = None
    commentaire: Annotated[str, _texte(500)] = ""
    jeton_pastille: Annotated[str, StringConstraints(max_length=100)] | None = None
    effectue_le: AwareDatetime | None = None


# ── Incidents ──


class Photo(Sortie):
    id: int
    url: str
    cree_le: datetime


class Incident(Sortie):
    id: int
    emplacement: str
    chambre_id: int | None
    etage_id: int | None
    lieu: str | None
    categorie: CategorieIncident
    gravite: GraviteIncident
    statut: StatutIncident
    titre: str
    description: str
    signale_par: Personne | None
    signale_le: datetime
    clos_par: Personne | None
    clos_le: datetime | None
    commentaire_resolution: str
    photos: list[Photo]


class IncidentCreation(Entree):
    chambre_id: int | None = None
    lieu: Detail80 = None
    etage_id: int | None = None
    titre: Annotated[str, _texte(140, 1)]
    categorie: CategorieIncident = CategorieIncident.autre
    gravite: GraviteIncident = GraviteIncident.mineur
    description: Annotated[str, _texte(4000)] = ""
    effectue_le: AwareDatetime | None = None


class IncidentModification(Entree):
    statut: StatutIncident = NON_FOURNI
    gravite: GraviteIncident = NON_FOURNI
    categorie: CategorieIncident = NON_FOURNI
    titre: Annotated[str, _texte(140, 1)] = NON_FOURNI
    description: Annotated[str, _texte(4000)] = NON_FOURNI
    commentaire_resolution: Texte2000 = NON_FOURNI


class PageIncidents(Sortie):
    elements: list[Incident]
    suivant: int | None


# ── Journal ──


class Acteur(Sortie):
    nature: NatureActeur
    id: int | None
    nom: str


class Evenement(Sortie):
    id: int
    type: TypeEvenement
    chambre_id: int | None
    jour: date | None
    acteur: Acteur
    donnees: dict[str, Any]
    effectue_le: datetime
    cree_le: datetime


class PageEvenements(Sortie):
    elements: list[Evenement]
    curseur: int


class PageHistorique(Sortie):
    elements: list[Evenement]
    suivant: int | None
