"""Tables. Les énumérations partagées avec l'API sont définies ici."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import JSON, Index, UniqueConstraint, text
from sqlmodel import Field, Relationship, SQLModel

from ma_gouvernante.db import DateHeureUTC, colonne_enum, maintenant


class RoleMembre(StrEnum):
    admin = "admin"
    gouvernante = "gouvernante"
    femme_de_menage = "femme_de_menage"
    maintenance = "maintenance"


class CategorieMenage(StrEnum):
    enchainement = "enchainement"
    arrivee = "arrivee"
    depart = "depart"
    recouche = "recouche"
    bloquee = "bloquee"
    libre = "libre"


class StatutMenage(StrEnum):
    a_faire = "a_faire"
    en_cours = "en_cours"
    a_controler = "a_controler"
    prete = "prete"
    ne_pas_deranger = "ne_pas_deranger"
    refus_recouche = "refus_recouche"


class SourceProgramme(StrEnum):
    manuel = "manuel"
    pms = "pms"


class CategorieIncident(StrEnum):
    plomberie = "plomberie"
    electricite = "electricite"
    mobilier = "mobilier"
    climatisation = "climatisation"
    serrurerie = "serrurerie"
    proprete = "proprete"
    linge = "linge"
    autre = "autre"


class GraviteIncident(StrEnum):
    mineur = "mineur"
    majeur = "majeur"
    bloquant = "bloquant"


class StatutIncident(StrEnum):
    ouvert = "ouvert"
    en_cours = "en_cours"
    resolu = "resolu"
    ignore = "ignore"


INCIDENT_NON_CLOS = (StatutIncident.ouvert, StatutIncident.en_cours)


class NatureActeur(StrEnum):
    utilisateur = "utilisateur"
    cle_api = "cle_api"


class TypeEvenement(StrEnum):
    hotel_modifie = "hotel.modifie"
    structure_modifiee = "structure.modifiee"
    chambre_scannee = "chambre.scannee"
    chambre_hors_service = "chambre.hors_service"
    chambre_en_service = "chambre.en_service"
    programme_remplace = "programme.remplace"
    fiche_modifiee = "fiche.modifiee"
    fiche_affectee = "fiche.affectee"
    fiche_statut_change = "fiche.statut_change"
    incident_signale = "incident.signale"
    incident_modifie = "incident.modifie"


def _date_heure(**options):
    return Field(sa_type=DateHeureUTC, **options)


def _cree_le():
    return _date_heure(default_factory=maintenant)


def _date_heure_ou_rien():
    return _date_heure(default=None, nullable=True)


def _hotel_id():
    return Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)


class Hotel(SQLModel, table=True):
    __tablename__ = "hotel"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    slug: str = Field(unique=True)
    fuseau_horaire: str = "Europe/Paris"
    controle_obligatoire: bool = True
    afficher_nom_client: bool = False
    programme_pilote: bool = False
    actif: bool = True
    cree_le: datetime = _cree_le()


class Utilisateur(SQLModel, table=True):
    __tablename__ = "utilisateur"

    id: int | None = Field(default=None, primary_key=True)
    identifiant: str = Field(unique=True)
    nom: str
    email: str | None = None
    mot_de_passe_hash: str
    super_admin: bool = False
    cree_le: datetime = _cree_le()


class Membre(SQLModel, table=True):
    __tablename__ = "membre"
    __table_args__ = (UniqueConstraint("hotel_id", "utilisateur_id", name="uq_membre_hotel_utilisateur"),)

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    utilisateur_id: int = Field(foreign_key="utilisateur.id", ondelete="CASCADE", index=True)
    role: RoleMembre = Field(sa_type=colonne_enum(RoleMembre))
    actif: bool = True
    cree_le: datetime = _cree_le()


class SessionConnexion(SQLModel, table=True):
    """Une session fermée est supprimée : une ligne présente et non expirée est valide."""

    __tablename__ = "session_connexion"

    id: int | None = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", ondelete="CASCADE", index=True)
    jeton_hash: str = Field(unique=True)
    appareil: str = ""
    cree_le: datetime = _cree_le()
    expire_le: datetime = _date_heure()


class CleApi(SQLModel, table=True):
    __tablename__ = "cle_api"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    nom: str
    prefixe: str
    cle_hash: str = Field(unique=True)
    cree_le: datetime = _cree_le()
    derniere_utilisation_le: datetime | None = _date_heure_ou_rien()
    revoquee_le: datetime | None = _date_heure_ou_rien()


class Etage(SQLModel, table=True):
    __tablename__ = "etage"
    __table_args__ = (UniqueConstraint("hotel_id", "numero", name="uq_etage_hotel_numero"),)

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    numero: int
    libelle: str


class Chambre(SQLModel, table=True):
    __tablename__ = "chambre"
    __table_args__ = (
        # Le nom d'une chambre archivée peut être repris.
        Index(
            "uq_chambre_hotel_nom",
            "hotel_id",
            "nom",
            unique=True,
            sqlite_where=text("archivee_le IS NULL"),
            postgresql_where=text("archivee_le IS NULL"),
        ),
        UniqueConstraint("hotel_id", "reference_externe", name="uq_chambre_hotel_reference"),
    )

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    etage_id: int = Field(foreign_key="etage.id", ondelete="RESTRICT", index=True)
    reference_externe: str | None = None
    nom: str
    ordre: int = 0
    type: str | None = None
    lits: str | None = None
    capacite: int | None = None
    equipements: list[str] = Field(default_factory=list, sa_type=JSON)
    notes: str = ""
    duree_recouche_min: int | None = None
    duree_depart_min: int | None = None
    hors_service: bool = False
    hors_service_motif: str | None = None
    hors_service_depuis: datetime | None = _date_heure_ou_rien()
    # Vrai si un incident a bloqué la chambre : sa clôture la débloque. Faux si c'est une décision manuelle.
    hors_service_par_incident: bool = False
    archivee_le: datetime | None = _date_heure_ou_rien()
    cree_le: datetime = _cree_le()

    @property
    def archivee(self) -> bool:
        return self.archivee_le is not None


class Pastille(SQLModel, table=True):
    __tablename__ = "pastille"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    chambre_id: int = Field(foreign_key="chambre.id", ondelete="CASCADE", index=True)
    jeton: str = Field(unique=True)
    emplacement: str = ""
    cree_le: datetime = _cree_le()
    dernier_scan_le: datetime | None = _date_heure_ou_rien()
    revoquee_le: datetime | None = _date_heure_ou_rien()


class Fiche(SQLModel, table=True):
    """Une chambre, un jour. Une chambre sans ligne vaut une fiche neuve : lire n'écrit jamais."""

    __tablename__ = "fiche"
    __table_args__ = (
        UniqueConstraint("chambre_id", "jour", name="uq_fiche_chambre_jour"),
        Index("ix_fiche_hotel_jour", "hotel_id", "jour"),
    )

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE")
    chambre_id: int = Field(foreign_key="chambre.id", ondelete="CASCADE")
    jour: date

    # Programme : saisi à la main ou poussé par le PMS.
    categorie: CategorieMenage = Field(default=CategorieMenage.libre, sa_type=colonne_enum(CategorieMenage))
    depart_fait: bool = False
    arrivee_faite: bool = False
    heure_depart: str | None = None
    heure_arrivee: str | None = None
    adultes: int | None = None
    enfants: int | None = None
    nom_client: str | None = None
    etiquettes: list[dict] = Field(default_factory=list, sa_type=JSON)
    consignes: str = ""
    prioritaire: bool = False
    source: SourceProgramme = Field(default=SourceProgramme.manuel, sa_type=colonne_enum(SourceProgramme))

    # Terrain : jamais touché par un nouvel envoi du programme.
    statut: StatutMenage = Field(default=StatutMenage.a_faire, sa_type=colonne_enum(StatutMenage))
    statut_depuis: datetime | None = _date_heure_ou_rien()
    affectee_a_id: int | None = Field(default=None, foreign_key="utilisateur.id", ondelete="SET NULL", index=True)
    note: str = ""
    debut_le: datetime | None = _date_heure_ou_rien()
    fin_le: datetime | None = _date_heure_ou_rien()
    controle_le: datetime | None = _date_heure_ou_rien()
    controle_par_id: int | None = Field(default=None, foreign_key="utilisateur.id", ondelete="SET NULL")
    dernier_scan_le: datetime | None = _date_heure_ou_rien()


class Incident(SQLModel, table=True):
    __tablename__ = "incident"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    # Soit une chambre, soit un lieu de l'hôtel, avec son étage s'il compte.
    chambre_id: int | None = Field(default=None, foreign_key="chambre.id", ondelete="CASCADE", index=True)
    etage_id: int | None = Field(default=None, foreign_key="etage.id", ondelete="SET NULL")
    lieu: str | None = None
    categorie: CategorieIncident = Field(sa_type=colonne_enum(CategorieIncident))
    gravite: GraviteIncident = Field(sa_type=colonne_enum(GraviteIncident))
    statut: StatutIncident = Field(default=StatutIncident.ouvert, sa_type=colonne_enum(StatutIncident))
    titre: str
    description: str = ""
    signale_par_id: int | None = Field(default=None, foreign_key="utilisateur.id", ondelete="SET NULL")
    signale_le: datetime = _cree_le()
    clos_par_id: int | None = Field(default=None, foreign_key="utilisateur.id", ondelete="SET NULL")
    clos_le: datetime | None = _date_heure_ou_rien()
    commentaire_resolution: str = ""

    chambre: Chambre | None = Relationship()
    etage: Etage | None = Relationship()
    photos: list["Photo"] = Relationship(sa_relationship_kwargs={"order_by": "Photo.id", "passive_deletes": "all"})

    @property
    def emplacement(self) -> str:
        if self.chambre:
            return f"Chambre {self.chambre.nom}"
        return f"{self.lieu}, {self.etage.libelle}" if self.etage else self.lieu

    @property
    def clos(self) -> bool:
        return self.statut not in INCIDENT_NON_CLOS

    @property
    def bloque_chambre(self) -> bool:
        return self.chambre_id is not None and self.gravite == GraviteIncident.bloquant and not self.clos


class Photo(SQLModel, table=True):
    __tablename__ = "photo"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    incident_id: int = Field(foreign_key="incident.id", ondelete="CASCADE", index=True)
    chemin: str
    cree_le: datetime = _cree_le()


class Evenement(SQLModel, table=True):
    """Journal en ajout seul : historique, temps réel et PMS lisent la même table."""

    __tablename__ = "evenement"
    __table_args__ = (
        Index("ix_evenement_hotel_id", "hotel_id", "id"),
        Index("ix_evenement_chambre_id", "chambre_id", "id"),
        # Un identifiant n'est jamais réutilisé : c'est un curseur.
        {"sqlite_autoincrement": True},
    )

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE")
    type: TypeEvenement = Field(sa_type=colonne_enum(TypeEvenement))
    chambre_id: int | None = Field(default=None, foreign_key="chambre.id", ondelete="CASCADE")
    jour: date | None = None
    acteur_nature: NatureActeur = Field(sa_type=colonne_enum(NatureActeur))
    acteur_id: int | None = None
    # Copié pour que le journal reste lisible si le compte change de nom ou disparaît.
    acteur_nom: str
    donnees: dict = Field(default_factory=dict, sa_type=JSON)
    effectue_le: datetime = _cree_le()
    cree_le: datetime = _cree_le()


class RequeteIdempotente(SQLModel, table=True):
    __tablename__ = "requete_idempotente"
    __table_args__ = (UniqueConstraint("acteur", "cle", name="uq_requete_acteur_cle"),)

    id: int | None = Field(default=None, primary_key=True)
    acteur: str
    cle: str
    empreinte: str
    statut_http: int
    reponse: dict = Field(sa_type=JSON)
    cree_le: datetime = _cree_le()
