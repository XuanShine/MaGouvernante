from datetime import timedelta

from sqlmodel import Session, select

from ma_gouvernante import modeles as m
from ma_gouvernante.db import maintenant
from ma_gouvernante.regles import jour_courant
from ma_gouvernante.securite import hacher_mot_de_passe

COMPTES = [
    ("superadmin", "Super-administrateur", "admin1234", None),
    ("admin", "Claire Admin", "admin1234", m.RoleMembre.admin),
    ("gouvernante", "Nadia Gouvernante", "gouv1234", m.RoleMembre.gouvernante),
    ("reception", "Karim Réception", "reception1234", m.RoleMembre.receptionniste),
    ("marie", "Marie Dupont", "marie1234", m.RoleMembre.femme_de_menage),
    ("sophie", "Sophie Martin", "sophie1234", m.RoleMembre.femme_de_menage),
    ("luc", "Luc Maintenance", "luc12345", m.RoleMembre.maintenance),
]

ETAGES = [(0, "Rez-de-chaussée"), (1, "1er étage"), (2, "2e étage")]

# nom, type, lits, capacité, équipements, notes
CHAMBRES = [
    ("001", "Double PMR", "1 lit 160", 2, ["Douche italienne", "Accès PMR"],
     "Barre d'appui à vérifier à chaque passage."),
    ("002", "Double Confort", "1 lit 160", 2, ["Douche", "Terrasse", "Coffre"], ""),
    ("101", "Double Supérieure", "1 lit 180", 2, ["Baignoire", "Balcon", "Minibar"],
     "Volet roulant fragile côté jardin."),
    ("102", "Twin", "2 lits 90", 2, ["Douche", "Balcon"], ""),
    ("103", "Double Classique", "1 lit 140", 2, ["Douche"], ""),
    ("104", "Simple", "1 lit 90", 1, ["Douche"], ""),
    ("201", "Suite Panorama", "1 lit 180 et canapé-lit", 4, ["Baignoire", "Balcon", "Machine à café", "Peignoirs"],
     "Remettre 4 capsules de café."),
    ("202", "Double Supérieure", "1 lit 160", 2, ["Douche", "Balcon", "Climatisation"], ""),
    ("203", "Double Classique", "1 lit 140", 2, ["Douche", "Climatisation"], ""),
    ("204", "Double Classique", "1 lit 140", 2, ["Douche"], ""),
]  # fmt: skip

_T = m.TypeMenage

# chambre, type, à qui, reste de la fiche, ménages (qui, début et fin en minutes avant maintenant),
# vérification (minutes avant maintenant, prête, note). La 104 n'a pas de fiche : rien à y faire.
AUJOURD_HUI = [
    ("001", _T.depart, ("marie",), {"parti": True, "heure_depart": "10:30"}, [], None),
    ("002", _T.recouche, ("marie",), {"note": "Serviettes à changer seulement si elles sont au sol."},
     [("marie", 12, None)], None),
    ("101", _T.depart, ("marie",),
     {"parti": True, "heure_depart": "11:00", "heure_arrivee": "14:00", "note": "Installer un lit bébé avant 14 h."},
     [], None),
    ("102", _T.recouche_plus, ("marie",), {}, [("marie", 70, 45)], None),
    ("103", _T.ne_pas_faire, (), {"heure_arrivee": "17:00", "note": "Déjà propre."}, [], None),
    ("201", _T.depart, ("sophie", "marie"),
     {"heure_depart": "12:00", "heure_arrivee": "16:00", "note": "Ouvrir le canapé-lit pour les enfants."}, [], None),
    ("202", _T.recouche, ("sophie",), {"ne_pas_deranger": True}, [], None),
    ("203", _T.depart, ("sophie",), {"parti": True}, [("sophie", 100, 65), ("marie", 95, 75)], (40, True, "")),
    ("204", _T.recouche, ("sophie",), {}, [("sophie", 60, 48)], (30, False, "Poussière sous le lit, refaire le sol.")),
]  # fmt: skip

DEMAIN = [
    ("001", _T.recouche, (), {}, [], None),
    ("101", _T.depart, (), {"heure_depart": "11:00", "heure_arrivee": "15:00"}, [], None),
    ("102", _T.depart, (), {"heure_depart": "09:00"}, [], None),
]


def _ajouter_fiches(db: Session, jour, fiches: list, chambres: dict[str, int], personnes: dict[str, int]) -> None:
    instant = maintenant()

    def il_y_a(minutes: int | None):
        return None if minutes is None else instant - timedelta(minutes=minutes)

    hotel_id = db.get(m.Chambre, chambres["001"]).hotel_id
    for nom, type_, qui, reste, menages, verification in fiches:
        fiche = m.FicheMenage(
            hotel_id=hotel_id,
            chambre_id=chambres[nom],
            jour=jour,
            type=type_,
            affectations=[m.Affectation(utilisateur_id=personnes[p]) for p in qui],
            menages=[
                m.Menage(auteur_id=personnes[auteur], debut=il_y_a(debut), fin=il_y_a(fin))
                for auteur, debut, fin in menages
            ],
            **reste,
        )
        if verification:
            minutes, pret, note = verification
            fiche.verifications = [
                m.Verification(auteur_id=personnes["gouvernante"], cree_le=il_y_a(minutes), pret=pret, note=note)
            ]
        db.add(fiche)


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
    chambres = {}
    for ordre, (nom, type_, lits, capacite, equipements, notes) in enumerate(CHAMBRES):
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
        chambres[nom] = chambre.id

    jour = jour_courant(hotel.fuseau_horaire)
    _ajouter_fiches(db, jour, AUJOURD_HUI, chambres, personnes)
    _ajouter_fiches(db, jour + timedelta(days=1), DEMAIN, chambres, personnes)
    for nom, note, urgent, auteur in (
        ("101", "Ampoule de la liseuse gauche grillée.", False, "marie"),
        ("201", "Le robinet du lavabo fuit.", True, "sophie"),
        (None, "Couloir du 1er étage, à côté de l'ascenseur : bloc de secours éteint.", False, "gouvernante"),
    ):
        db.add(
            m.Signalement(
                hotel_id=hotel.id,
                chambre_id=chambres[nom] if nom else None,
                note=note,
                urgent=urgent,
                auteur_id=personnes[auteur],
            )
        )
    db.commit()
    comptes = "\n".join(f"  {identifiant:<12} {mot_de_passe}" for identifiant, _nom, mot_de_passe, _role in COMPTES)
    return f"Hôtel Le Panorama créé. Comptes de démonstration :\n{comptes}"
