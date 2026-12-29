from datetime import timedelta

from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante.db import maintenant
from ma_gouvernante.securite import hacher_mot_de_passe, nouveau_jeton_pastille
from ma_gouvernante.workflow import jour_courant

COMPTES = [
    ("superadmin", "Super-administrateur", "admin1234", None),
    ("admin", "Claire Admin", "admin1234", m.RoleMembre.admin),
    ("gouvernante", "Nadia Gouvernante", "gouv1234", m.RoleMembre.gouvernante),
    ("marie", "Marie Dupont", "marie1234", m.RoleMembre.femme_de_menage),
    ("sophie", "Sophie Martin", "sophie1234", m.RoleMembre.femme_de_menage),
    ("luc", "Luc Maintenance", "luc12345", m.RoleMembre.maintenance),
]

ETAGES = [(0, "Rez-de-chaussée"), (1, "1er étage"), (2, "2e étage")]

_C, _S = m.CategorieMenage, m.StatutMenage

# nom, type, lits, capacité, équipements, notes, catégorie, statut, à qui, reste de la fiche
CHAMBRES = [
    ("001", "Double PMR", "1 lit 160", 2, ["Douche italienne", "Accès PMR"],
     "Barre d'appui à vérifier à chaque passage.",
     _C.depart, _S.a_faire, "marie", {"depart_fait": True, "heure_depart": "10:30"}),
    ("002", "Double Confort", "1 lit 160", 2, ["Douche", "Terrasse", "Coffre"], "",
     _C.recouche, _S.en_cours, "marie",
     {"adultes": 2, "consignes": "Serviettes à changer seulement si elles sont au sol."}),
    ("101", "Double Supérieure", "1 lit 180", 2, ["Baignoire", "Balcon", "Minibar"],
     "Volet roulant fragile côté jardin.",
     _C.enchainement, _S.a_faire, "marie",
     {"depart_fait": True, "heure_depart": "11:00", "heure_arrivee": "14:00", "adultes": 2, "enfants": 1,
      "prioritaire": True, "consignes": "Installer un lit bébé avant 14 h.",
      "etiquettes": [{"nom": "Lit bébé", "couleur": "#8a5a00"}]}),
    ("102", "Twin", "2 lits 90", 2, ["Douche", "Balcon"], "",
     _C.arrivee, _S.a_controler, "marie", {"heure_arrivee": "15:00", "adultes": 2, "consignes": "Lits séparés."}),
    ("103", "Double Classique", "1 lit 140", 2, ["Douche"], "", _C.libre, _S.prete, "sophie", {}),
    ("201", "Suite Panorama", "1 lit 180 et canapé-lit", 4, ["Baignoire", "Balcon", "Machine à café", "Peignoirs"],
     "Remettre 4 capsules de café.",
     _C.enchainement, _S.a_faire, "sophie",
     {"heure_depart": "12:00", "heure_arrivee": "16:00", "adultes": 2, "enfants": 2,
      "consignes": "Ouvrir le canapé-lit pour les enfants.", "etiquettes": [{"nom": "VIP", "couleur": "#6d2e46"}]}),
    ("202", "Double Supérieure", "1 lit 160", 2, ["Douche", "Balcon", "Climatisation"], "",
     _C.recouche, _S.ne_pas_deranger, "sophie", {"adultes": 1}),
    ("203", "Double Classique", "1 lit 140", 2, ["Douche", "Climatisation"], "",
     _C.depart, _S.prete, "sophie", {"depart_fait": True}),
]  # fmt: skip


def creer_demo(db: Session) -> str:
    if db.exec(select(m.Hotel.id).where(m.Hotel.slug == "panorama")).first():
        return "L'hôtel de démonstration existe déjà, rien n'a été modifié."

    hotel = m.Hotel(nom="Hôtel Le Panorama", slug="panorama")
    db.add(hotel)
    db.flush()

    personnes = {}
    for identifiant, nom, mot_de_passe, role in COMPTES:
        utilisateur = m.Utilisateur(
            identifiant=identifiant,
            nom=nom,
            mot_de_passe_hash=hacher_mot_de_passe(mot_de_passe),
            super_admin=role is None,
        )
        db.add(utilisateur)
        db.flush()
        personnes[identifiant] = utilisateur.id
        if role:
            db.add(m.Membre(hotel_id=hotel.id, utilisateur_id=utilisateur.id, role=role))

    etages = {numero: m.Etage(hotel_id=hotel.id, numero=numero, libelle=libelle) for numero, libelle in ETAGES}
    db.add_all(etages.values())
    db.flush()

    jour, instant = jour_courant(hotel.fuseau_horaire), maintenant()
    for ordre, ligne in enumerate(CHAMBRES):
        nom, type_, lits, capacite, equipements, notes, categorie, statut, qui, reste = ligne
        chambre = m.Chambre(
            hotel_id=hotel.id,
            etage_id=etages[int(nom[0])].id,
            nom=nom,
            ordre=ordre,
            type=type_,
            lits=lits,
            capacite=capacite,
            equipements=equipements,
            notes=notes,
            duree_recouche_min=15,
            duree_depart_min=30,
        )
        db.add(chambre)
        db.flush()
        commencee = statut in (_S.en_cours, _S.a_controler, _S.prete)
        finie = statut in (_S.a_controler, _S.prete)
        jeton = nouveau_jeton_pastille()
        db.add(m.Pastille(hotel_id=hotel.id, chambre_id=chambre.id, jeton=jeton, emplacement="Porte"))
        db.add(
            m.Fiche(
                hotel_id=hotel.id,
                chambre_id=chambre.id,
                jour=jour,
                categorie=categorie,
                statut=statut,
                statut_depuis=instant,
                affectee_a_id=personnes[qui],
                debut_le=instant - timedelta(minutes=40) if commencee else None,
                fin_le=instant - timedelta(minutes=10) if finie else None,
                nom_client=None if categorie == _C.libre else "Famille Démo",
                **reste,
            )
        )
        if nom == "101":
            db.add(
                m.Incident(
                    hotel_id=hotel.id,
                    chambre_id=chambre.id,
                    categorie=m.CategorieIncident.electricite,
                    gravite=m.GraviteIncident.mineur,
                    titre="Ampoule de la liseuse gauche grillée",
                    description="À remplacer avant la prochaine arrivée si possible.",
                    signale_par_id=personnes["marie"],
                )
            )
    db.add(
        m.Incident(
            hotel_id=hotel.id,
            lieu="Couloir",
            etage_id=etages[1].id,
            categorie=m.CategorieIncident.electricite,
            gravite=m.GraviteIncident.majeur,
            titre="Bloc de secours éteint",
            description="À côté de l'ascenseur.",
            signale_par_id=personnes["sophie"],
        )
    )
    db.commit()
    comptes = "\n".join(f"  {identifiant:<12} {mot_de_passe}" for identifiant, _nom, mot_de_passe, _role in COMPTES)
    return f"Hôtel Le Panorama créé. Comptes de démonstration :\n{comptes}"
