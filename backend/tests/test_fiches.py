"""Préparer la journée : créer, modifier, affecter, supprimer des fiches."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from conftest import JOUR, Appelant, Etablissement

from ma_gouvernante.regles import jour_courant

DEMAIN = (jour_courant("Europe/Paris") + timedelta(days=1)).isoformat()


def test_une_chambre_peut_ne_pas_avoir_de_fiche(hotel: Etablissement) -> None:
    programme = hotel.menage.get(f"programmes/{JOUR}")
    assert [c["nom"] for c in programme["chambres"]] == ["101", "102"]
    assert programme["fiches"] == [] and programme["curseur"] == 0
    assert [a["role"] for a in programme["affectables"]] == ["femme_de_menage", "admin", "gouvernante"]
    hotel.menage.fiche(hotel.chambre, attendu=404)
    assert hotel.menage.actions() == [], "lire n'écrit rien"


def test_la_receptionniste_prepare_demain(hotel: Etablissement) -> None:
    chemin = f"programmes/{DEMAIN}"
    depart = {"chambre_id": hotel.chambre, "type": "depart", "heure_depart": "11:00", "note": "Mme Durand part tôt"}
    programme = hotel.reception.patch(
        chemin, {"fiches": [depart, {"chambre_id": hotel.chambre_2, "type": "recouche_plus"}]}
    )
    premiere, seconde = programme["fiches"]
    assert (premiere["type"], premiere["heure_depart"], premiere["note"]) == ("depart", "11:00", "Mme Durand part tôt")
    assert (premiere["statut"], premiere["prete"], premiere["parti"]) == ("a_faire", False, False)
    assert seconde["type"] == "recouche_plus"
    assert hotel.reception.get(f"programmes/{JOUR}")["fiches"] == [], "les autres jours ne bougent pas"

    # Un champ absent ne change pas, une chambre absente non plus.
    changements = {"fiches": [{"chambre_id": hotel.chambre, "heure_arrivee": "15:00"}]}
    premiere, seconde = hotel.reception.patch(chemin, changements)["fiches"]
    assert (premiere["heure_depart"], premiere["heure_arrivee"]) == ("11:00", "15:00")
    assert seconde["type"] == "recouche_plus"

    programme = hotel.reception.patch(chemin, {"supprimer": [hotel.chambre]})
    assert [f["chambre_id"] for f in programme["fiches"]] == [hotel.chambre_2]
    hotel.reception.patch(chemin, {"supprimer": [hotel.chambre]})
    assert hotel.reception.actions() == ["fiche.creee", "fiche.creee", "fiche.modifiee", "fiche.supprimee"]
    assert "Durand" not in str(hotel.admin.historique()), "un nom de client reste sur la fiche"


def test_preparer_enregistre_tout_ou_rien(hotel: Etablissement, voisin: Etablissement) -> None:
    chemin, bonne = f"programmes/{JOUR}", {"chambre_id": hotel.chambre, "type": "depart"}
    for corps in (
        {"fiches": [bonne, {"chambre_id": hotel.chambre_2, "note": "sans type"}]},
        {"fiches": [bonne, {"chambre_id": voisin.chambre, "type": "depart"}]},
        {"fiches": [bonne, bonne]},
        {"fiches": [bonne], "supprimer": [hotel.chambre]},
        {"fiches": [bonne, {"chambre_id": hotel.chambre_2, "type": "depart", "heure_depart": "25:00"}]},
        {"fiches": [bonne, {"chambre_id": hotel.chambre_2, "type": "depart", "affecte_ids": [voisin.ids["admin"]]}]},
    ):
        hotel.gouvernante.patch(chemin, corps, attendu=422)
    assert hotel.gouvernante.get(chemin)["fiches"] == [] and hotel.gouvernante.actions() == []


class TestDroits:
    def test_chaque_champ_a_le_sien(self, hotel: Etablissement) -> None:
        ch, lina = hotel.chambre, hotel.ids["femme_de_menage"]
        hotel.reception.preparer(ch, type="recouche")
        essais = {
            "type": ({"type": "depart"}, {"admin", "gouvernante", "reception"}),
            "heure": ({"heure_depart": "10:00"}, {"admin", "gouvernante", "reception"}),
            "note": ({"note": "Lit bébé"}, {"admin", "gouvernante", "reception"}),
            "affecter": ({"affecte_ids": [lina]}, {"admin", "gouvernante"}),
            "parti": ({"parti": True}, {"admin", "gouvernante", "reception", "menage"}),
            "ne pas déranger": ({"ne_pas_deranger": True}, {"admin", "gouvernante", "reception", "menage"}),
        }
        for nom, (champs, permis) in essais.items():
            for role in ("admin", "gouvernante", "reception", "menage", "maintenance"):
                getattr(hotel, role).preparer(ch, **champs, attendu=200 if role in permis else 403)
            assert nom
        # Un seul champ interdit suffit à tout refuser.
        hotel.menage.preparer(ch, parti=False, note="x", attendu=403)
        assert hotel.menage.fiche(ch)["parti"] is True

    def test_creer_supprimer_et_preparer(self, hotel: Etablissement) -> None:
        for qui in (hotel.menage, hotel.maintenance):
            qui.preparer(hotel.chambre, type="depart", attendu=403)
            qui.patch(f"programmes/{JOUR}", {"fiches": []}, attendu=403)
            qui.delete(f"programmes/{JOUR}/fiches/{hotel.chambre}", attendu=403)
        # Cocher une chambre sans fiche ne la crée pas.
        assert hotel.menage.preparer(hotel.chambre, parti=True, attendu=404)["code"] == "introuvable"
        refus = hotel.reception.preparer(hotel.chambre, parti=True, attendu=422)
        assert refus["erreurs"][0]["champ"] == "type"

        lina = hotel.ids["femme_de_menage"]
        avec_personne = {"fiches": [{"chambre_id": hotel.chambre, "type": "depart", "affecte_ids": [lina]}]}
        hotel.reception.patch(f"programmes/{JOUR}", avec_personne, attendu=403)
        (fiche,) = hotel.gouvernante.patch(f"programmes/{JOUR}", avec_personne)["fiches"]
        assert [p["utilisateur_id"] for p in fiche["affectes"]] == [lina]

    def test_supprimer(self, hotel: Etablissement) -> None:
        chemin = f"programmes/{JOUR}/fiches/{hotel.chambre}"
        hotel.reception.delete(chemin, attendu=404)
        hotel.reception.preparer(hotel.chambre, type="depart")
        hotel.menage.commencer(hotel.chambre)
        assert hotel.reception.delete(chemin, attendu=409)["code"] == "fiche_commencee"
        hotel.reception.patch(f"programmes/{JOUR}", {"supprimer": [hotel.chambre]}, attendu=409)
        hotel.menage.annuler(hotel.chambre)
        hotel.reception.delete(chemin, attendu=204)
        hotel.reception.fiche(hotel.chambre, attendu=404)
        # Ce qui s'est passé reste lisible.
        traces = hotel.admin.get(f"chambres/{hotel.chambre}/historique")["elements"]
        assert [(x["action"], x["fiche_id"]) for x in traces] == [
            ("fiche.supprimee", None),
            ("menage.annule", None),
            ("menage.commence", None),
            ("fiche.creee", None),
        ]
        assert traces[0]["details"] == {"jour": JOUR}


def test_effacer_et_valider_les_champs(hotel: Etablissement) -> None:
    hotel.gouvernante.preparer(hotel.chambre, type="depart", heure_depart="11:00", note=" Lit bébé ")
    fiche = hotel.gouvernante.preparer(hotel.chambre, heure_depart=None)
    assert (fiche["heure_depart"], fiche["note"], fiche["type"]) == (None, "Lit bébé", "depart")
    for faux in ({"heure_depart": "25:00"}, {"type": None}, {"type": "x"}, {"parti": None}, {"inconnu": 1}):
        hotel.gouvernante.preparer(hotel.chambre, **faux, attendu=422)
    avant = len(hotel.gouvernante.actions())
    hotel.gouvernante.preparer(hotel.chambre, type="depart", note="Lit bébé")
    assert len(hotel.gouvernante.actions()) == avant, "redire la même chose ne laisse pas de trace"


def test_l_historique_dit_ce_qui_a_change(hotel: Etablissement) -> None:
    hotel.reception.preparer(hotel.chambre, type="recouche", note="Mme Durand")
    hotel.menage.preparer(hotel.chambre, ne_pas_deranger=True)
    creee, cochee = hotel.admin.historique()
    assert creee["details"] == {
        "jour": JOUR,
        "statut": "a_faire",
        "prete": False,
        "champs": {"type": "recouche", "note": None},
    }
    assert (cochee["details"]["statut"], cochee["details"]["champs"]) == ("ne_pas_deranger", {"ne_pas_deranger": True})
    assert cochee["auteur"] == {
        "nature": "utilisateur",
        "id": hotel.ids["femme_de_menage"],
        "nom": "femme_de_menage azur",
    }


class TestAffectation:
    @staticmethod
    def ids(fiche: dict) -> list[int]:
        return [p["utilisateur_id"] for p in fiche["affectes"]]

    def test_un_etage_a_plusieurs_personnes(self, hotel: Etablissement, voisin: Etablissement) -> None:
        chemin, etage = f"programmes/{JOUR}/affectations", [hotel.chambre, hotel.chambre_2]
        lina, nadia = hotel.ids["femme_de_menage"], hotel.ids["gouvernante"]
        hotel.gouvernante.preparer(hotel.chambre, type="depart")
        refus = hotel.gouvernante.post(chemin, {"chambre_ids": etage, "ajouter": [lina]}, attendu=422)
        assert "102" in refus["detail"], "102 n'a pas de fiche"
        hotel.gouvernante.preparer(hotel.chambre_2, type="recouche")
        depart = hotel.gouvernante.get(f"programmes/{JOUR}")["curseur"]

        fiches = hotel.gouvernante.post(chemin, {"chambre_ids": etage, "ajouter": [nadia, lina, lina]})
        assert [self.ids(f) for f in fiches] == [[lina, nadia]] * 2, "par nom"
        hotel.gouvernante.post(chemin, {"chambre_ids": etage, "ajouter": [lina]})
        traces = hotel.gouvernante.historique(depart)
        assert [x["action"] for x in traces] == ["fiche.affectee"] * 2, "refaire à l'identique ne dit rien"
        assert traces[0]["details"]["noms"] == ["femme_de_menage azur", "gouvernante azur"]

        # Retirer une personne d'une chambre, puis en ajouter une à tout l'étage : les autres restent.
        hotel.gouvernante.post(chemin, {"chambre_ids": [hotel.chambre], "retirer": [lina]})
        admin = hotel.ids["admin"]
        fiches = hotel.gouvernante.post(chemin, {"chambre_ids": etage, "ajouter": [admin], "retirer": [nadia]})
        assert [set(self.ids(f)) for f in fiches] == [{admin}, {admin, lina}]

        for exclu in (hotel.ids["maintenance"], hotel.ids["receptionniste"], voisin.ids["femme_de_menage"]):
            hotel.gouvernante.post(chemin, {"chambre_ids": etage, "ajouter": [exclu]}, attendu=422)
        hotel.gouvernante.post(chemin, {"chambre_ids": etage, "ajouter": [lina], "retirer": [lina]}, attendu=422)
        for interdit in (hotel.menage, hotel.reception):
            interdit.post(chemin, {"chambre_ids": etage, "ajouter": [lina]}, attendu=403)

    def test_une_fiche_remplace_toute_la_liste(self, hotel: Etablissement) -> None:
        lina, nadia = hotel.ids["femme_de_menage"], hotel.ids["gouvernante"]
        assert self.ids(hotel.gouvernante.preparer(hotel.chambre, type="depart")) == []
        assert self.ids(hotel.gouvernante.preparer(hotel.chambre, affecte_ids=[lina, nadia])) == [lina, nadia]
        assert self.ids(hotel.gouvernante.preparer(hotel.chambre, note="Lit bébé")) == [lina, nadia]
        assert self.ids(hotel.gouvernante.preparer(hotel.chambre, affecte_ids=[nadia])) == [nadia]
        assert self.ids(hotel.gouvernante.preparer(hotel.chambre, affecte_ids=[])) == []
        hotel.gouvernante.preparer(hotel.chambre, affecte_ids=None, attendu=422)

    def test_garder_une_personne_qui_ne_fait_plus_le_menage(self, hotel: Etablissement) -> None:
        lina, nadia = hotel.ids["femme_de_menage"], hotel.ids["gouvernante"]
        hotel.gouvernante.preparer(hotel.chambre, type="depart", affecte_ids=[lina])
        (membre,) = [x for x in hotel.admin.get("membres") if x["utilisateur_id"] == lina]
        hotel.admin.patch(f"membres/{membre['id']}", {"role": "maintenance"})
        assert self.ids(hotel.gouvernante.preparer(hotel.chambre, affecte_ids=[lina, nadia])) == [lina, nadia]
        hotel.gouvernante.preparer(hotel.chambre, affecte_ids=[nadia])
        hotel.gouvernante.preparer(hotel.chambre, affecte_ids=[lina, nadia], attendu=422)

    def test_supprimer_une_fiche_confiee(self, hotel: Etablissement) -> None:
        hotel.gouvernante.preparer(hotel.chambre, type="depart", affecte_ids=[hotel.ids["femme_de_menage"]])
        hotel.gouvernante.delete(f"programmes/{JOUR}/fiches/{hotel.chambre}", attendu=204)
        assert hotel.gouvernante.preparer(hotel.chambre, type="recouche")["affectes"] == []

    def test_simultanees(self, hotel: Etablissement) -> None:
        """Deux encadrants confient le même étage au même moment : aucun n'efface l'autre."""
        for chambre in (hotel.chambre, hotel.chambre_2):
            hotel.gouvernante.preparer(chambre, type="depart")
        qui = [hotel.ids[role] for role in ("femme_de_menage", "gouvernante", "admin")]

        def affecter(i: int) -> None:
            chambres = [hotel.chambre, hotel.chambre_2][:: 1 if i % 2 else -1]
            corps = {"chambre_ids": chambres, "ajouter": [qui[i % 3]]}
            hotel.gouvernante.post(f"programmes/{JOUR}/affectations", corps)

        with ThreadPoolExecutor(6) as fils:
            list(fils.map(affecter, range(12)))
        for chambre in (hotel.chambre, hotel.chambre_2):
            assert set(self.ids(hotel.admin.fiche(chambre))) == set(qui)


def test_deux_creations_simultanees(hotel: Etablissement) -> None:
    """La réception et la gouvernante préparent la même chambre au même moment : une seule fiche."""

    def creer(i: int) -> int:
        qui = hotel.reception if i % 2 else hotel.gouvernante
        return qui.preparer(hotel.chambre, type="depart", heure_depart=f"1{i}:00")["id"]

    with ThreadPoolExecutor(6) as fils:
        assert len(set(fils.map(creer, range(6)))) == 1
    assert sorted(hotel.admin.actions()) == ["fiche.creee"] + ["fiche.modifiee"] * 5


class TestPms:
    def test_mêmes_droits_que_la_reception(self, hotel: Etablissement, pms: Appelant) -> None:
        sejour = {"chambre_id": hotel.chambre, "type": "depart", "heure_depart": "11:00"}
        hotel.gouvernante.preparer(hotel.chambre, type="recouche")
        hotel.menage.commencer(hotel.chambre)
        (fiche,) = pms.patch(f"programmes/{JOUR}", {"fiches": [sejour]})["fiches"]
        assert (fiche["type"], fiche["statut"]) == ("depart", "en_cours"), "le travail de terrain est conservé"

        curseur = pms.get(f"programmes/{JOUR}")["curseur"]
        pms.patch(f"programmes/{JOUR}", {"fiches": [sejour]})
        assert pms.historique(curseur) == [], "envoi identique, rien à signaler"

        assert pms.preparer(hotel.chambre, parti=True)["parti"] is True
        assert pms.historique()[-1]["auteur"]["nature"] == "cle_api"
        pms.preparer(hotel.chambre, affecte_ids=[], attendu=403)
        pms.commencer(hotel.chambre, attendu=403)
        pms.verifier(hotel.chambre, True, attendu=403)
        signalement = pms.post("signalements", {"note": "Porte du parking bloquée"}, attendu=201)
        assert signalement["auteur"] is None

    def test_synchroniser_les_chambres(self, hotel: Etablissement, pms: Appelant) -> None:
        hotel.admin.patch(f"chambres/{hotel.chambre}", {"notes": "Volet fragile"})

        def ligne(reference: str, nom: str, etage: int) -> dict:
            return {"reference_externe": reference, "nom": nom, "etage": etage}

        envoi = {"chambres": [ligne("a", "101", 1), ligne("b", "201", 2)], "archiver_absentes": True}
        parc = {c["nom"]: c for c in pms.put("chambres", envoi)}
        assert parc.keys() == {"101", "102", "201"}, "102 n'est pas gérée par le PMS, on n'y touche pas"
        assert (parc["101"]["id"], parc["101"]["notes"]) == (hotel.chambre, "Volet fragile")
        assert [e["libelle"] for e in pms.get("etages")] == ["1er étage", "Étage 2"]

        curseur = pms.get(f"programmes/{JOUR}")["curseur"]
        pms.put("chambres", envoi)
        assert pms.actions(curseur) == []

        renommee = {"chambres": [ligne("a", "101 bis", 1)], "archiver_absentes": True}
        assert [c["nom"] for c in pms.put("chambres", renommee)] == ["101 bis", "102"]
        assert {c["nom"] for c in pms.put("chambres", envoi)} == {"101", "102", "201"}, "l'archivée revient"
        doublon = {"chambres": [ligne("a", "101", 1), ligne("c", "101", 1)]}
        assert pms.put("chambres", doublon, attendu=409)["code"] == "doublon"

    def test_synchroniser_respecte_le_rangement(self, hotel: Etablissement, pms: Appelant) -> None:
        def noms(*parc: tuple[str, int], **ordre) -> list[str]:
            lignes = [{"reference_externe": nom, "nom": nom, "etage": etage, **ordre} for nom, etage in parc]
            return [c["nom"] for c in pms.put("chambres", {"chambres": lignes})]

        assert noms(("102", 1), ("103", 1), ("101", 1)) == ["101", "102", "103"]
        premier = hotel.admin.get("etages")[0]["id"]
        parc = {c["nom"]: c["id"] for c in hotel.admin.get("chambres")}
        hotel.admin.put(f"etages/{premier}/ordre", {"chambres": [parc["103"], parc["101"], parc["102"]]})
        assert noms(("101", 1), ("102", 1), ("103", 1)) == ["103", "101", "102"]
        assert noms(("100", 1), ("201", 2)) == ["103", "101", "102", "100", "201"]
        assert noms(("201", 1)) == ["103", "101", "102", "100", "201"], "arrivée d'un autre étage"
        assert noms(("102", 1), ordre=0) == ["102", "103", "101", "100", "201"], "le PMS peut imposer le sien"


@pytest.mark.parametrize("jour", [JOUR, DEMAIN])
def test_archiver_une_chambre_cache_sa_fiche(hotel: Etablissement, jour: str) -> None:
    hotel.gouvernante.preparer(hotel.chambre, jour=jour, type="depart")
    hotel.gouvernante.patch(f"chambres/{hotel.chambre}", {"archivee": True})
    assert hotel.gouvernante.get(f"programmes/{jour}")["fiches"] == []
    hotel.gouvernante.fiche(hotel.chambre, jour, attendu=404)
