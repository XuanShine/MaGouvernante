from datetime import date, datetime

from pydantic import BaseModel, Field

from ma_gouvernante.models import (
    CategorieIncident,
    CategorieMenage,
    GraviteIncident,
    OrigineDonnee,
    RoleHotel,
    StatutIncident,
    StatutMenage,
    TypeAction,
)


class HotelDisponibleOut(BaseModel):
    id: int
    nom: str
    slug: str
    role: RoleHotel


class HotelOut(BaseModel):
    id: int
    nom: str
    slug: str
    fuseau_horaire: str
    controle_gouvernante_obligatoire: bool
    afficher_nom_client: bool
    pilotage_pms_actif: bool
    pms_source: str | None
    actif: bool
    cree_le: datetime


class HotelCreateIn(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9-]+$")
    fuseau_horaire: str = "Europe/Paris"
    controle_gouvernante_obligatoire: bool = True
    afficher_nom_client: bool = False


class HotelSuperAdminUpdateIn(BaseModel):
    nom: str | None = Field(default=None, min_length=1, max_length=120)
    fuseau_horaire: str | None = None
    controle_gouvernante_obligatoire: bool | None = None
    afficher_nom_client: bool | None = None
    actif: bool | None = None


class HotelParametresUpdateIn(BaseModel):
    nom: str | None = Field(default=None, min_length=1, max_length=120)
    fuseau_horaire: str | None = None
    controle_gouvernante_obligatoire: bool | None = None
    afficher_nom_client: bool | None = None


class UserMeOut(BaseModel):
    id: int
    identifiant: str
    email: str | None
    nom: str
    langue: str
    est_super_admin: bool


class AuthMeOut(BaseModel):
    user: UserMeOut
    hotel: HotelOut | None
    role: RoleHotel | None
    hotels_disponibles: list[HotelDisponibleOut]
    session_id: int
    token: str | None = None


class LoginIn(BaseModel):
    identifiant: str = Field(min_length=1)
    password: str = Field(min_length=1)
    appareil: str = ""


class SwitchHotelIn(BaseModel):
    hotel_id: int


class SessionOut(BaseModel):
    id: int
    hotel_actif_id: int | None
    appareil: str
    expire_le: datetime
    revoquee_le: datetime | None
    cree_le: datetime
    courante: bool


class MembreOut(BaseModel):
    membre_id: int
    user_id: int
    identifiant: str
    email: str | None
    nom: str
    role: RoleHotel
    actif: bool
    user_actif: bool
    langue: str


class MembreCreateIn(BaseModel):
    identifiant: str = Field(min_length=2, max_length=64)
    nom: str = Field(min_length=1, max_length=120)
    email: str | None = None
    password: str | None = Field(default=None, min_length=4)
    role: RoleHotel
    langue: str = "fr"


class MembreUpdateIn(BaseModel):
    nom: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = None
    role: RoleHotel | None = None
    actif: bool | None = None
    password: str | None = Field(default=None, min_length=4)
    langue: str | None = None


class EtageOut(BaseModel):
    id: int
    hotel_id: int
    numero: int
    libelle: str
    ordre: int


class EtageCreateIn(BaseModel):
    numero: int
    libelle: str = Field(min_length=1, max_length=80)
    ordre: int = 0


class EtageUpdateIn(BaseModel):
    numero: int | None = None
    libelle: str | None = Field(default=None, min_length=1, max_length=80)
    ordre: int | None = None


class ChambreOut(BaseModel):
    id: int
    hotel_id: int
    etage_id: int
    external_id: str | None
    nom: str
    position: int
    type_chambre: str | None
    configuration_lits: str | None
    capacite_personnes: int | None
    equipements: list[str]
    notes_permanentes: str
    duree_estimee_recouche_min: int | None
    duree_estimee_depart_min: int | None
    statut_courant: StatutMenage
    hors_service: bool
    statut_modifie_le: datetime
    active: bool


class ChambreCreateIn(BaseModel):
    etage_id: int
    nom: str = Field(min_length=1, max_length=50)
    position: int = 0
    external_id: str | None = None
    type_chambre: str | None = None
    configuration_lits: str | None = None
    capacite_personnes: int | None = None
    equipements: list[str] = Field(default_factory=list)
    notes_permanentes: str = ""
    duree_estimee_recouche_min: int | None = None
    duree_estimee_depart_min: int | None = None


class ChambreUpdateIn(BaseModel):
    etage_id: int | None = None
    nom: str | None = Field(default=None, min_length=1, max_length=50)
    position: int | None = None
    external_id: str | None = None
    type_chambre: str | None = None
    configuration_lits: str | None = None
    capacite_personnes: int | None = None
    equipements: list[str] | None = None
    notes_permanentes: str | None = None
    duree_estimee_recouche_min: int | None = None
    duree_estimee_depart_min: int | None = None
    hors_service: bool | None = None
    active: bool | None = None


class TagNfcOut(BaseModel):
    id: int
    hotel_id: int
    chambre_id: int
    chambre_nom: str | None = None
    token: str
    url_ndef: str
    uid_materiel: str | None
    emplacement: str
    actif: bool
    cree_le: datetime
    dernier_scan_le: datetime | None


class TagNfcCreateIn(BaseModel):
    emplacement: str = ""
    uid_materiel: str | None = None


class TagNfcUpdateIn(BaseModel):
    emplacement: str | None = None
    uid_materiel: str | None = None
    actif: bool | None = None


class TagNfcResolveOut(BaseModel):
    tag_id: int
    chambre_id: int
    chambre_nom: str
    etage_id: int
    statut_courant: StatutMenage
    token: str


class EtiquetteOut(BaseModel):
    nom: str
    couleur: str = "#0f766e"


class FicheProgrammeIn(BaseModel):
    categorie: CategorieMenage | None = None
    depart_fait: bool | None = None
    arrivee_faite: bool | None = None
    heure_check_out: str | None = None
    heure_check_in: str | None = None
    adultes: int | None = None
    enfants: int | None = None
    nom_client: str | None = None
    etiquettes: list[EtiquetteOut] | None = None
    consignes_reception: str | None = None
    bloquee_pms: bool | None = None
    prioritaire: bool | None = None
    assignee_user_id: int | None = None
    notes_menage: str | None = None


class NoteMenageIn(BaseModel):
    notes_menage: str


class AffectationIn(BaseModel):
    date_jour: date | None = None
    assignee_user_id: int | None = None
    chambre_ids: list[int] = Field(default_factory=list)
    etage_id: int | None = None


class TransitionIn(BaseModel):
    nouveau_statut: StatutMenage
    commentaire: str = ""
    via_nfc: bool = False
    tag_token: str | None = None


class ActionPrincipaleOut(BaseModel):
    cible: StatutMenage
    libelle: str
    variante: str


class FicheChambreOut(BaseModel):
    fiche_id: int
    chambre_id: int
    etage_id: int
    chambre_nom: str
    position: int
    type_chambre: str | None
    configuration_lits: str | None
    capacite_personnes: int | None
    hors_service: bool
    date_jour: date
    source_programme: OrigineDonnee
    categorie: CategorieMenage
    depart_fait: bool
    arrivee_faite: bool
    heure_check_out: str | None
    heure_check_in: str | None
    adultes: int | None
    enfants: int | None
    nom_client: str | None
    etiquettes: list[dict]
    consignes_reception: str
    bloquee_pms: bool
    prioritaire: bool
    statut_menage: StatutMenage
    assignee_user_id: int | None
    assignee_nom: str | None
    notes_menage: str
    debut_menage_le: datetime | None
    fin_menage_le: datetime | None
    valide_le: datetime | None
    dernier_scan_nfc_le: datetime | None
    incidents_ouverts_count: int
    action_principale: ActionPrincipaleOut | None
    transitions_autorisees: list[StatutMenage]


class EtageProgrammeOut(BaseModel):
    etage_id: int
    numero: int
    libelle: str
    ordre: int
    chambres: list[FicheChambreOut]
    nb_pretes: int
    nb_total: int


class ProgrammeResumeOut(BaseModel):
    total: int
    a_faire: int
    en_cours: int
    a_controler: int
    pretes: int
    ne_pas_deranger: int
    refus_recouche: int
    hors_service: int
    incidents_ouverts: int


class NfcIndexItemOut(BaseModel):
    token: str
    chambre_id: int


class AssigneeOptionOut(BaseModel):
    user_id: int
    nom: str
    role: RoleHotel


class ProgrammeJourOut(BaseModel):
    date_jour: date
    hotel_id: int
    pilotage_pms_actif: bool
    controle_gouvernante_obligatoire: bool
    etages: list[EtageProgrammeOut]
    resume: ProgrammeResumeOut
    assignees: list[AssigneeOptionOut]
    nfc_index: list[NfcIndexItemOut]


class PhotoIncidentOut(BaseModel):
    id: int
    url: str
    taille_octets: int
    cree_le: datetime


class IncidentOut(BaseModel):
    id: int
    hotel_id: int
    chambre_id: int
    chambre_nom: str
    fiche_jour_id: int | None
    signale_par_user_id: int | None
    signale_par_nom: str | None
    categorie: CategorieIncident
    gravite: GraviteIncident
    statut: StatutIncident
    titre: str
    description: str
    bloquer_chambre: bool
    resolu_par_user_id: int | None
    resolu_par_nom: str | None
    commentaire_resolution: str
    cree_le: datetime
    resolu_le: datetime | None
    photos: list[PhotoIncidentOut]


class IncidentCreateIn(BaseModel):
    chambre_id: int
    date_jour: date | None = None
    categorie: CategorieIncident = CategorieIncident.autre
    gravite: GraviteIncident = GraviteIncident.mineur
    titre: str = Field(min_length=1, max_length=140)
    description: str = ""
    bloquer_chambre: bool = False


class IncidentUpdateIn(BaseModel):
    statut: StatutIncident | None = None
    gravite: GraviteIncident | None = None
    categorie: CategorieIncident | None = None
    titre: str | None = Field(default=None, min_length=1, max_length=140)
    description: str | None = None
    commentaire_resolution: str | None = None
    debloquer_chambre: bool = False


class HistoriqueActionOut(BaseModel):
    id: int
    type_action: TypeAction
    user_id: int | None
    user_nom: str | None
    ancien_statut: str | None
    nouveau_statut: str | None
    via_nfc: bool
    commentaire: str
    cree_le: datetime


class ChambreDetailOut(BaseModel):
    chambre: ChambreOut
    etage: EtageOut
    fiche: FicheChambreOut
    incidents_ouverts: list[IncidentOut]
    tags_nfc: list[TagNfcOut]
    historique: list[HistoriqueActionOut]
