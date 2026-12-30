"""Tables. Les énumérations partagées avec l'API sont définies ici."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import JSON, Index, UniqueConstraint, text
from sqlmodel import Field, Relationship, SQLModel

from ma_gouvernante.db import DateHeureUTC, colonne_enum, maintenant


class RoleMembre(StrEnum):
    admin = "admin"
    gouvernante = "gouvernante"
    receptionniste = "receptionniste"
    femme_de_menage = "femme_de_menage"
    maintenance = "maintenance"


class TypeMenage(StrEnum):
    depart = "depart"
    recouche = "recouche"
    recouche_plus = "recouche_plus"
    changement_chambre = "changement_chambre"
    ne_pas_faire = "ne_pas_faire"
    autre = "autre"


class TypePointage(StrEnum):
    arrivee = "in"
    depart = "out"


class NatureAuteur(StrEnum):
    utilisateur = "utilisateur"
    cle_api = "cle_api"


class ActionHistorique(StrEnum):
    hotel_modifie = "hotel.modifie"
    structure_modifiee = "structure.modifiee"
    fiche_creee = "fiche.creee"
    fiche_modifiee = "fiche.modifiee"
    fiche_affectee = "fiche.affectee"
    fiche_supprimee = "fiche.supprimee"
    menage_commence = "menage.commence"
    menage_fini = "menage.fini"
    menage_annule = "menage.annule"
    verification_faite = "verification.faite"
    signalement_cree = "signalement.cree"
    signalement_modifie = "signalement.modifie"
    signalement_note = "signalement.note"
    signalement_resolu = "signalement.resolu"
    signalement_rouvert = "signalement.rouvert"


def _date_heure(**options):
    return Field(sa_type=DateHeureUTC, **options)


def _cree_le():
    return _date_heure(default_factory=maintenant)


def _date_heure_ou_rien():
    return _date_heure(default=None, nullable=True)


def _hotel_id():
    return Field(foreign_key="hotel.id", ondelete="CASCADE", index=True)


def _utilisateur_id():
    """Une personne citée : la ligne survit au compte."""
    return Field(default=None, foreign_key="utilisateur.id", ondelete="SET NULL")


def _roles(*au_depart: RoleMembre):
    """Un réglage de l'hôtel : les rôles concernés."""
    return Field(default_factory=lambda: list(au_depart), sa_type=JSON)


def _enfants(tri: str) -> dict:
    return {"order_by": tri, "cascade": "all, delete-orphan", "passive_deletes": True}


class Hotel(SQLModel, table=True):
    __tablename__ = "hotel"

    id: int | None = Field(default=None, primary_key=True)
    nom: str
    slug: str = Field(unique=True)
    fuseau_horaire: str = "Europe/Paris"
    heure_planification: str = "18:00"
    # Rôles qui n'ont accès à l'hôtel qu'entre leur arrivée et leur départ.
    roles_pointage: list[str] = _roles(RoleMembre.gouvernante, RoleMembre.femme_de_menage)
    # Ce que chacun peut faire : voir `regles.REGLABLES`.
    roles_preparation: list[str] = _roles(RoleMembre.admin, RoleMembre.gouvernante, RoleMembre.receptionniste)
    roles_affectation: list[str] = _roles(RoleMembre.admin, RoleMembre.gouvernante)
    roles_chambres: list[str] = _roles(RoleMembre.admin, RoleMembre.gouvernante, RoleMembre.receptionniste)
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


class Pointage(SQLModel, table=True):
    """Une arrivée ou un départ. L'heure est celle du serveur."""

    __tablename__ = "pointage"
    __table_args__ = (Index("ix_pointage_dernier", "hotel_id", "auteur_id", "instant"),)

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE")
    # Un compte qui a pointé ne se supprime pas : ses heures ne seraient plus à personne.
    auteur_id: int = Field(foreign_key="utilisateur.id", ondelete="RESTRICT")
    instant: datetime = _date_heure(default_factory=maintenant)
    type: TypePointage = Field(sa_type=colonne_enum(TypePointage))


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
    roles: list[str] = Field(sa_type=JSON)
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
    archivee_le: datetime | None = _date_heure_ou_rien()
    cree_le: datetime = _cree_le()

    @property
    def archivee(self) -> bool:
        return self.archivee_le is not None


class FicheMenage(SQLModel, table=True):
    """Ce qu'il y a à faire dans une chambre un jour donné. Son statut se calcule : voir `regles.statut_de`."""

    __tablename__ = "fiche_menage"
    __table_args__ = (
        UniqueConstraint("chambre_id", "jour", name="uq_fiche_menage_chambre_jour"),
        Index("ix_fiche_menage_hotel_jour", "hotel_id", "jour"),
    )

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE")
    chambre_id: int = Field(foreign_key="chambre.id", ondelete="CASCADE")
    jour: date
    type: TypeMenage = Field(sa_type=colonne_enum(TypeMenage))
    heure_depart: str | None = None
    heure_arrivee: str | None = None
    parti: bool = False
    ne_pas_deranger: bool = False
    note: str = ""
    cree_le: datetime = _cree_le()

    affectations: list["Affectation"] = Relationship(sa_relationship_kwargs=_enfants("Affectation.utilisateur_id"))
    menages: list["Menage"] = Relationship(sa_relationship_kwargs=_enfants("Menage.debut, Menage.id"))
    verifications: list["Verification"] = Relationship(
        sa_relationship_kwargs=_enfants("Verification.cree_le, Verification.id")
    )


class Affectation(SQLModel, table=True):
    """Une chambre peut être confiée à plusieurs personnes."""

    __tablename__ = "affectation"

    fiche_id: int = Field(foreign_key="fiche_menage.id", ondelete="CASCADE", primary_key=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", ondelete="CASCADE", primary_key=True, index=True)


class Menage(SQLModel, table=True):
    """Le passage d'une personne dans une chambre. Deux personnes ensemble font deux ménages."""

    __tablename__ = "menage"
    __table_args__ = (
        Index(
            "uq_menage_en_cours",
            "fiche_id",
            "auteur_id",
            unique=True,
            sqlite_where=text("fin IS NULL"),
            postgresql_where=text("fin IS NULL"),
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    fiche_id: int = Field(foreign_key="fiche_menage.id", ondelete="CASCADE", index=True)
    auteur_id: int | None = _utilisateur_id()
    debut: datetime = _date_heure()
    fin: datetime | None = _date_heure_ou_rien()


class Verification(SQLModel, table=True):
    __tablename__ = "verification"

    id: int | None = Field(default=None, primary_key=True)
    fiche_id: int = Field(foreign_key="fiche_menage.id", ondelete="CASCADE", index=True)
    auteur_id: int | None = _utilisateur_id()
    cree_le: datetime = _cree_le()
    pret: bool
    note: str = ""

    signalements: list["Signalement"] = Relationship(
        sa_relationship_kwargs={"order_by": "Signalement.id", "passive_deletes": "all"}
    )


class Signalement(SQLModel, table=True):
    __tablename__ = "signalement"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    # Vide hors d'une chambre : la note dit alors de quel endroit il s'agit.
    chambre_id: int | None = Field(default=None, foreign_key="chambre.id", ondelete="CASCADE", index=True)
    verification_id: int | None = Field(default=None, foreign_key="verification.id", ondelete="SET NULL", index=True)
    note: str
    urgent: bool = False
    auteur_id: int | None = _utilisateur_id()
    cree_le: datetime = _cree_le()
    resolu_le: datetime | None = _date_heure_ou_rien()
    resolu_par_id: int | None = _utilisateur_id()

    chambre: Chambre | None = Relationship()
    photos: list["Photo"] = Relationship(sa_relationship_kwargs=_enfants("Photo.id"))
    notes: list["NoteSignalement"] = Relationship(sa_relationship_kwargs=_enfants("NoteSignalement.id"))


class NoteSignalement(SQLModel, table=True):
    """Ce qu'on ajoute à un signalement après coup. Son texte d'origine ne change pas."""

    __tablename__ = "note_signalement"

    id: int | None = Field(default=None, primary_key=True)
    signalement_id: int = Field(foreign_key="signalement.id", ondelete="CASCADE", index=True)
    auteur_id: int | None = _utilisateur_id()
    note: str
    cree_le: datetime = _cree_le()


class Photo(SQLModel, table=True):
    __tablename__ = "photo"

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = _hotel_id()
    signalement_id: int = Field(foreign_key="signalement.id", ondelete="CASCADE", index=True)
    chemin: str
    cree_le: datetime = _cree_le()


class Historique(SQLModel, table=True):
    """En ajout seul : les personnes, le temps réel et le PMS lisent la même table."""

    __tablename__ = "historique"
    __table_args__ = (
        Index("ix_historique_hotel_id", "hotel_id", "id"),
        Index("ix_historique_chambre_id", "chambre_id", "id"),
        # Un identifiant n'est jamais réutilisé : c'est un curseur.
        {"sqlite_autoincrement": True},
    )

    id: int | None = Field(default=None, primary_key=True)
    hotel_id: int = Field(foreign_key="hotel.id", ondelete="CASCADE")
    action: ActionHistorique = Field(sa_type=colonne_enum(ActionHistorique))
    auteur_nature: NatureAuteur = Field(sa_type=colonne_enum(NatureAuteur))
    auteur_id: int | None = None
    # Copié pour que l'historique reste lisible si le compte change de nom ou disparaît.
    auteur_nom: str
    chambre_id: int | None = Field(default=None, foreign_key="chambre.id", ondelete="CASCADE")
    fiche_id: int | None = Field(default=None, foreign_key="fiche_menage.id", ondelete="SET NULL", index=True)
    signalement_id: int | None = Field(default=None, foreign_key="signalement.id", ondelete="SET NULL", index=True)
    details: dict = Field(default_factory=dict, sa_type=JSON)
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
