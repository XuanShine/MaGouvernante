from datetime import UTC, date, datetime
from enum import StrEnum

from sqlalchemy import JSON, Column, Index, UniqueConstraint, text
from sqlmodel import AutoString, Field, Relationship, SQLModel

_LA_BASE_DECIDE = {"passive_deletes": "all"}


class RoleHotel(StrEnum):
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
    hors_service = "hors_service"


class OrigineDonnee(StrEnum):
    manuel = "manuel"
    pms = "pms"


class TypeAction(StrEnum):
    scan_nfc = "scan_nfc"
    changement_statut = "changement_statut"
    affectation = "affectation"
    reprise_demandee = "reprise_demandee"
    incident_cree = "incident_cree"
    incident_resolu = "incident_resolu"
    forcage_pms = "forcage_pms"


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


def utcnow() -> datetime:
    return datetime.now(UTC)


class Hotel(SQLModel, table=True):
    __tablename__ = "hotel"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    slug: str = Field(unique=True, index=True)
    fuseau_horaire: str = Field(default="Europe/Paris", sa_column_kwargs={"server_default": "Europe/Paris"})
    controle_gouvernante_obligatoire: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    afficher_nom_client: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    pilotage_pms_actif: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    pms_source: str | None = None
    actif: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    cree_le: datetime = Field(default_factory=utcnow)

    membres: list["MembreHotel"] = Relationship(back_populates="hotel", sa_relationship_kwargs=_LA_BASE_DECIDE)
    etages: list["Etage"] = Relationship(back_populates="hotel", sa_relationship_kwargs=_LA_BASE_DECIDE)
    chambres: list["Chambre"] = Relationship(back_populates="hotel", sa_relationship_kwargs=_LA_BASE_DECIDE)


class User(SQLModel, table=True):
    __tablename__ = "user"

    id: int | None = Field(default=None, primary_key=True)
    identifiant: str = Field(unique=True, index=True)
    email: str | None = None
    nom: str
    password_hash: str
    pin_hash: str | None = None
    langue: str = Field(default="fr", sa_column_kwargs={"server_default": "fr"})
    est_super_admin: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    actif: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    cree_le: datetime = Field(default_factory=utcnow)

    membres: list["MembreHotel"] = Relationship(back_populates="user", sa_relationship_kwargs=_LA_BASE_DECIDE)
    sessions: list["SessionAuth"] = Relationship(back_populates="user", sa_relationship_kwargs=_LA_BASE_DECIDE)


class MembreHotel(SQLModel, table=True):
    __tablename__ = "membre_hotel"
    __table_args__ = (UniqueConstraint("hotel_id", "user_id", name="uq_membre_hotel_user"),)

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    user_id: int = Field(foreign_key="user.id", ondelete="CASCADE", index=True)
    role: RoleHotel = Field(sa_type=AutoString)
    actif: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    cree_le: datetime = Field(default_factory=utcnow)

    hotel: Hotel = Relationship(back_populates="membres")
    user: User = Relationship(back_populates="membres")


class SessionAuth(SQLModel, table=True):
    __tablename__ = "session_auth"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", ondelete="CASCADE", index=True)
    hotel_actif_id: int | None = Field(default=None, foreign_key="hotel.id", ondelete="SET NULL")
    token_hash: str = Field(unique=True, index=True)
    appareil: str = Field(default="", sa_column_kwargs={"server_default": ""})
    expire_le: datetime
    revoquee_le: datetime | None = None
    cree_le: datetime = Field(default_factory=utcnow)

    user: User = Relationship(back_populates="sessions")


class CleApi(SQLModel, table=True):
    __tablename__ = "cle_api"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    nom: str
    prefixe: str
    cle_hash: str = Field(unique=True)
    actif: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    derniere_utilisation_le: datetime | None = None
    cree_le: datetime = Field(default_factory=utcnow)


class Etage(SQLModel, table=True):
    __tablename__ = "etage"
    __table_args__ = (UniqueConstraint("hotel_id", "numero", name="uq_etage_hotel_numero"),)

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    numero: int
    libelle: str
    ordre: int = Field(default=0, sa_column_kwargs={"server_default": "0"})

    hotel: Hotel = Relationship(back_populates="etages")
    chambres: list["Chambre"] = Relationship(back_populates="etage", sa_relationship_kwargs=_LA_BASE_DECIDE)


class Chambre(SQLModel, table=True):
    __tablename__ = "chambre"
    __table_args__ = (
        UniqueConstraint("hotel_id", "nom", name="uq_chambre_hotel_nom"),
        Index(
            "uq_chambre_hotel_external_id",
            "hotel_id",
            "external_id",
            unique=True,
            sqlite_where=text("external_id IS NOT NULL"),
            postgresql_where=text("external_id IS NOT NULL"),
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    etage_id: int = Field(foreign_key="etage.id", ondelete="RESTRICT", index=True)
    external_id: str | None = None
    nom: str
    position: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    type_chambre: str | None = None
    configuration_lits: str | None = None
    capacite_personnes: int | None = None
    equipements: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    notes_permanentes: str = Field(default="", sa_column_kwargs={"server_default": ""})
    duree_estimee_recouche_min: int | None = None
    duree_estimee_depart_min: int | None = None
    statut_courant: StatutMenage = Field(default=StatutMenage.a_faire, sa_type=AutoString)
    hors_service: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    statut_modifie_le: datetime = Field(default_factory=utcnow)
    active: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    cree_le: datetime = Field(default_factory=utcnow)
    modifie_le: datetime = Field(default_factory=utcnow)

    hotel: Hotel = Relationship(back_populates="chambres")
    etage: Etage = Relationship(back_populates="chambres")
    tags_nfc: list["TagNfc"] = Relationship(back_populates="chambre", sa_relationship_kwargs=_LA_BASE_DECIDE)
    fiches_jour: list["FicheChambreJour"] = Relationship(
        back_populates="chambre", sa_relationship_kwargs=_LA_BASE_DECIDE
    )
    incidents: list["Incident"] = Relationship(back_populates="chambre", sa_relationship_kwargs=_LA_BASE_DECIDE)


class TagNfc(SQLModel, table=True):
    __tablename__ = "tag_nfc"
    __table_args__ = (Index("ix_tag_nfc_hotel_uid", "hotel_id", "uid_materiel"),)

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    chambre_id: int = Field(foreign_key="chambre.id", ondelete="CASCADE", index=True)
    token: str = Field(unique=True, index=True)
    uid_materiel: str | None = None
    emplacement: str = Field(default="", sa_column_kwargs={"server_default": ""})
    actif: bool = Field(default=True, sa_column_kwargs={"server_default": "1"})
    cree_le: datetime = Field(default_factory=utcnow)
    dernier_scan_le: datetime | None = None

    chambre: Chambre = Relationship(back_populates="tags_nfc")


class FicheChambreJour(SQLModel, table=True):
    __tablename__ = "fiche_chambre_jour"
    __table_args__ = (
        UniqueConstraint("chambre_id", "date_jour", name="uq_fiche_chambre_date"),
        Index("ix_fiche_hotel_date", "hotel_id", "date_jour"),
    )

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    chambre_id: int = Field(foreign_key="chambre.id", ondelete="CASCADE", index=True)
    date_jour: date = Field(index=True)

    # Couche Programme (manuel V1 / piloté PMS Phase 2)
    source_programme: OrigineDonnee = Field(default=OrigineDonnee.manuel, sa_type=AutoString)
    categorie: CategorieMenage = Field(default=CategorieMenage.libre, sa_type=AutoString)
    depart_fait: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    arrivee_faite: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    heure_check_out: str | None = None
    heure_check_in: str | None = None
    adultes: int | None = None
    enfants: int | None = None
    nom_client: str | None = None
    etiquettes: list[dict] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    consignes_reception: str = Field(default="", sa_column_kwargs={"server_default": ""})
    bloquee_pms: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    prioritaire: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    programme_sync_le: datetime | None = None

    # Couche Terrain (jamais écrasée par un re-push du programme)
    statut_menage: StatutMenage = Field(default=StatutMenage.a_faire, sa_type=AutoString)
    assignee_user_id: int | None = Field(default=None, foreign_key="user.id", ondelete="SET NULL", index=True)
    notes_menage: str = Field(default="", sa_column_kwargs={"server_default": ""})
    debut_menage_le: datetime | None = None
    fin_menage_le: datetime | None = None
    valide_le: datetime | None = None
    valide_par_user_id: int | None = Field(default=None, foreign_key="user.id", ondelete="SET NULL")
    dernier_scan_nfc_le: datetime | None = None
    statut_modifie_le: datetime = Field(default_factory=utcnow)
    force_par_pms_le: datetime | None = None

    chambre: Chambre = Relationship(back_populates="fiches_jour")


class HistoriqueAction(SQLModel, table=True):
    __tablename__ = "historique_action"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    chambre_id: int = Field(foreign_key="chambre.id", ondelete="CASCADE", index=True)
    fiche_jour_id: int | None = Field(default=None, foreign_key="fiche_chambre_jour.id", ondelete="SET NULL")
    user_id: int | None = Field(default=None, foreign_key="user.id", ondelete="SET NULL")
    type_action: TypeAction = Field(sa_type=AutoString)
    ancien_statut: str | None = None
    nouveau_statut: str | None = None
    via_nfc: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    tag_nfc_id: int | None = Field(default=None, foreign_key="tag_nfc.id", ondelete="SET NULL")
    commentaire: str = Field(default="", sa_column_kwargs={"server_default": ""})
    cree_le: datetime = Field(default_factory=utcnow, index=True)


class Incident(SQLModel, table=True):
    __tablename__ = "incident"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    chambre_id: int = Field(foreign_key="chambre.id", ondelete="CASCADE", index=True)
    fiche_jour_id: int | None = Field(default=None, foreign_key="fiche_chambre_jour.id", ondelete="SET NULL")
    signale_par_user_id: int | None = Field(default=None, foreign_key="user.id", ondelete="SET NULL")
    categorie: CategorieIncident = Field(default=CategorieIncident.autre, sa_type=AutoString)
    gravite: GraviteIncident = Field(default=GraviteIncident.mineur, sa_type=AutoString)
    statut: StatutIncident = Field(default=StatutIncident.ouvert, sa_type=AutoString)
    titre: str
    description: str = Field(default="", sa_column_kwargs={"server_default": ""})
    bloquer_chambre: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    resolu_par_user_id: int | None = Field(default=None, foreign_key="user.id", ondelete="SET NULL")
    commentaire_resolution: str = Field(default="", sa_column_kwargs={"server_default": ""})
    cree_le: datetime = Field(default_factory=utcnow)
    resolu_le: datetime | None = None

    chambre: Chambre = Relationship(back_populates="incidents")
    photos: list["PhotoIncident"] = Relationship(back_populates="incident", sa_relationship_kwargs=_LA_BASE_DECIDE)


class PhotoIncident(SQLModel, table=True):
    __tablename__ = "photo_incident"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    incident_id: int = Field(foreign_key="incident.id", ondelete="CASCADE", index=True)
    chemin_fichier: str
    taille_octets: int
    cree_le: datetime = Field(default_factory=utcnow)

    incident: Incident = Relationship(back_populates="photos")


class EvenementSortant(SQLModel, table=True):
    __tablename__ = "evenement_sortant"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)
    chambre_id: int | None = None
    external_chambre_id: str | None = None
    type_evenement: str
    payload: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    cree_le: datetime = Field(default_factory=utcnow)
