from sqlmodel import Session, select

from ma_gouvernante.db import get_engine
from ma_gouvernante.models import (
    CategorieIncident,
    CategorieMenage,
    Chambre,
    Etage,
    FicheChambreJour,
    GraviteIncident,
    Hotel,
    Incident,
    MembreHotel,
    OrigineDonnee,
    RoleHotel,
    StatutIncident,
    StatutMenage,
    TagNfc,
    User,
    utcnow,
)
from ma_gouvernante.security import generer_token_nfc, hash_password
from ma_gouvernante.workflow import date_jour_hotel


def _get_or_create_user(
    session: Session,
    *,
    identifiant: str,
    nom: str,
    password: str,
    est_super_admin: bool = False,
) -> User:
    user = session.exec(select(User).where(User.identifiant == identifiant)).first()
    if user is not None:
        return user
    user = User(
        identifiant=identifiant,
        nom=nom,
        password_hash=hash_password(password),
        est_super_admin=est_super_admin,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _ensure_membre(session: Session, hotel_id: int, user_id: int, role: RoleHotel) -> None:
    membre = session.exec(
        select(MembreHotel).where(MembreHotel.hotel_id == hotel_id, MembreHotel.user_id == user_id)
    ).first()
    if membre is None:
        session.add(MembreHotel(hotel_id=hotel_id, user_id=user_id, role=role))
        session.commit()


def run_seed(session: Session) -> None:
    _get_or_create_user(
        session,
        identifiant="superadmin",
        nom="Super Administrateur",
        password="admin1234",
        est_super_admin=True,
    )

    hotel = session.exec(select(Hotel).where(Hotel.slug == "panorama")).first()
    if hotel is None:
        hotel = Hotel(
            nom="Hôtel Le Panorama",
            slug="panorama",
            fuseau_horaire="Europe/Paris",
            controle_gouvernante_obligatoire=True,
            afficher_nom_client=False,
        )
        session.add(hotel)
        session.commit()
        session.refresh(hotel)

    assert hotel.id is not None

    admin = _get_or_create_user(session, identifiant="admin", nom="Claire Admin", password="admin1234")
    gouv = _get_or_create_user(session, identifiant="gouvernante", nom="Nadia Gouvernante", password="gouv1234")
    marie = _get_or_create_user(session, identifiant="marie", nom="Marie Dupont", password="marie1234")
    sophie = _get_or_create_user(session, identifiant="sophie", nom="Sophie Martin", password="sophie1234")

    assert admin.id and gouv.id and marie.id and sophie.id
    _ensure_membre(session, hotel.id, admin.id, RoleHotel.admin)
    _ensure_membre(session, hotel.id, gouv.id, RoleHotel.gouvernante)
    _ensure_membre(session, hotel.id, marie.id, RoleHotel.femme_de_menage)
    _ensure_membre(session, hotel.id, sophie.id, RoleHotel.femme_de_menage)

    etages_spec = [
        (0, "Rez-de-chaussée", 0),
        (1, "1er étage", 1),
        (2, "2e étage", 2),
    ]
    etages_map: dict[int, Etage] = {}
    for numero, libelle, ordre in etages_spec:
        etage = session.exec(
            select(Etage).where(Etage.hotel_id == hotel.id, Etage.numero == numero)
        ).first()
        if etage is None:
            etage = Etage(hotel_id=hotel.id, numero=numero, libelle=libelle, ordre=ordre)
            session.add(etage)
            session.commit()
            session.refresh(etage)
        etages_map[numero] = etage

    chambres_spec = [
        {
            "nom": "001",
            "etage": 0,
            "pos": 1,
            "type": "PMR Double",
            "lits": "1 lit 160",
            "cap": 2,
            "equipements": ["douche_italienne", "acces_pmr", "tv"],
            "notes": "Salle de bain adaptée PMR.",
            "cat": CategorieMenage.depart,
            "statut": StatutMenage.a_faire,
            "assignee": marie.id,
            "depart_fait": True,
            "heure_out": "10:30",
            "consignes": "Vérifier barre d'appui.",
            "etiquettes": [{"nom": "Départ matinal", "couleur": "#0ea5e9"}],
        },
        {
            "nom": "002",
            "etage": 0,
            "pos": 2,
            "type": "Double Confort",
            "lits": "1 lit 160",
            "cap": 2,
            "equipements": ["douche", "terrasse", "coffre"],
            "notes": "",
            "cat": CategorieMenage.recouche,
            "statut": StatutMenage.en_cours,
            "assignee": marie.id,
            "adultes": 2,
            "consignes": "Changer serviettes uniquement si au sol.",
            "etiquettes": [],
        },
        {
            "nom": "101",
            "etage": 1,
            "pos": 1,
            "type": "Double Supérieure",
            "lits": "1 lit 180",
            "cap": 2,
            "equipements": ["baignoire", "balcon", "minibar", "coffre"],
            "notes": "Volet roulant côté jardin sensible.",
            "cat": CategorieMenage.enchainement,
            "statut": StatutMenage.a_faire,
            "assignee": marie.id,
            "depart_fait": True,
            "heure_out": "11:00",
            "heure_in": "14:00",
            "adultes": 2,
            "enfants": 1,
            "prioritaire": True,
            "consignes": "Installer un lit bébé avant 14h.",
            "etiquettes": [
                {"nom": "Lit bébé", "couleur": "#f59e0b"},
                {"nom": "Prioritaire", "couleur": "#ef4444"},
            ],
        },
        {
            "nom": "102",
            "etage": 1,
            "pos": 2,
            "type": "Twin",
            "lits": "2 lits 90",
            "cap": 2,
            "equipements": ["douche", "balcon"],
            "notes": "",
            "cat": CategorieMenage.arrivee,
            "statut": StatutMenage.a_controler,
            "assignee": marie.id,
            "heure_in": "15:00",
            "adultes": 2,
            "consignes": "Préparer en configuration lits séparés.",
            "etiquettes": [{"nom": "Twin", "couleur": "#8b5cf6"}],
        },
        {
            "nom": "103",
            "etage": 1,
            "pos": 3,
            "type": "Double Classique",
            "lits": "1 lit 140",
            "cap": 2,
            "equipements": ["douche"],
            "notes": "",
            "cat": CategorieMenage.libre,
            "statut": StatutMenage.prete,
            "assignee": sophie.id,
            "consignes": "",
            "etiquettes": [],
        },
        {
            "nom": "201",
            "etage": 2,
            "pos": 1,
            "type": "Suite Panorama",
            "lits": "1 lit 180 + canapé-lit",
            "cap": 4,
            "equipements": ["baignoire", "balcon", "machine_cafe", "peignoirs"],
            "notes": "Vérifier capsules café Nespresso.",
            "cat": CategorieMenage.enchainement,
            "statut": StatutMenage.a_faire,
            "assignee": sophie.id,
            "depart_fait": False,
            "heure_out": "12:00",
            "heure_in": "16:00",
            "adultes": 2,
            "enfants": 2,
            "consignes": "Ouvrir le canapé-lit pour les enfants.",
            "etiquettes": [{"nom": "VIP", "couleur": "#d97706"}],
        },
        {
            "nom": "202",
            "etage": 2,
            "pos": 2,
            "type": "Double Supérieure",
            "lits": "1 lit 160",
            "cap": 2,
            "equipements": ["douche", "balcon", "climatisation"],
            "notes": "",
            "cat": CategorieMenage.recouche,
            "statut": StatutMenage.ne_pas_deranger,
            "assignee": sophie.id,
            "adultes": 1,
            "consignes": "",
            "etiquettes": [],
        },
        {
            "nom": "203",
            "etage": 2,
            "pos": 3,
            "type": "Double Classique",
            "lits": "1 lit 140",
            "cap": 2,
            "equipements": ["douche", "climatisation"],
            "notes": "",
            "cat": CategorieMenage.depart,
            "statut": StatutMenage.prete,
            "assignee": sophie.id,
            "depart_fait": True,
            "consignes": "",
            "etiquettes": [],
        },
    ]

    jour = date_jour_hotel(hotel)
    now = utcnow()
    chambre_101: Chambre | None = None

    for spec in chambres_spec:
        chambre = session.exec(
            select(Chambre).where(Chambre.hotel_id == hotel.id, Chambre.nom == spec["nom"])
        ).first()
        if chambre is None:
            etage = etages_map[spec["etage"]]
            assert etage.id is not None
            chambre = Chambre(
                hotel_id=hotel.id,
                etage_id=etage.id,
                nom=spec["nom"],
                position=spec["pos"],
                type_chambre=spec["type"],
                configuration_lits=spec["lits"],
                capacite_personnes=spec["cap"],
                equipements=spec["equipements"],
                notes_permanentes=spec["notes"],
                duree_estimee_recouche_min=15,
                duree_estimee_depart_min=30,
                statut_courant=spec["statut"],
                statut_modifie_le=now,
            )
            session.add(chambre)
            session.commit()
            session.refresh(chambre)

        assert chambre.id is not None
        if chambre.nom == "101":
            chambre_101 = chambre

        tag_existant = session.exec(select(TagNfc).where(TagNfc.chambre_id == chambre.id)).first()
        if tag_existant is None:
            session.add(
                TagNfc(
                    hotel_id=hotel.id,
                    chambre_id=chambre.id,
                    token=generer_token_nfc(),
                    emplacement="Encadrement porte",
                )
            )
            session.commit()

        fiche = session.exec(
            select(FicheChambreJour).where(
                FicheChambreJour.chambre_id == chambre.id,
                FicheChambreJour.date_jour == jour,
            )
        ).first()
        if fiche is None:
            fiche = FicheChambreJour(
                hotel_id=hotel.id,
                chambre_id=chambre.id,
                date_jour=jour,
                source_programme=OrigineDonnee.manuel,
                categorie=spec["cat"],
                depart_fait=spec.get("depart_fait", False),
                heure_check_out=spec.get("heure_out"),
                heure_check_in=spec.get("heure_in"),
                adultes=spec.get("adultes"),
                enfants=spec.get("enfants"),
                nom_client="Client Démo",
                etiquettes=spec["etiquettes"],
                consignes_reception=spec["consignes"],
                prioritaire=spec.get("prioritaire", False),
                statut_menage=spec["statut"],
                assignee_user_id=spec["assignee"],
                statut_modifie_le=now,
            )
            session.add(fiche)
            session.commit()

    if chambre_101 is not None and chambre_101.id is not None:
        inc = session.exec(
            select(Incident).where(Incident.hotel_id == hotel.id, Incident.chambre_id == chambre_101.id)
        ).first()
        if inc is None:
            session.add(
                Incident(
                    hotel_id=hotel.id,
                    chambre_id=chambre_101.id,
                    signale_par_user_id=marie.id,
                    categorie=CategorieIncident.electricite,
                    gravite=GraviteIncident.mineur,
                    statut=StatutIncident.ouvert,
                    titre="Ampoule liseuse gauche grillée",
                    description="À remplacer avant la prochaine arrivée si possible.",
                    bloquer_chambre=False,
                )
            )
            session.commit()


def main() -> None:
    with Session(get_engine()) as session:
        run_seed(session)
    print("Seed MaGouvernante terminé.")


if __name__ == "__main__":
    main()
