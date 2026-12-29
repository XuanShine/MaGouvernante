"""Programme du jour, statuts, hors service."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from conftest import JOUR, Appelant, Etablissement

from ma_gouvernante.modeles import StatutMenage
from ma_gouvernante.workflow import RoleAcces, etapes_suivantes, jour_courant

AUJOURD_HUI = jour_courant("Europe/Paris").isoformat()


def test_lire_n_ecrit_rien(hotel: Etablissement) -> None:
    programme = hotel.menage.get(f"programmes/{JOUR}")
    assert [c["nom"] for c in programme["chambres"]] == ["101", "102"]
    assert [(f["categorie"], f["statut"], f["etat"]) for f in programme["fiches"]] == [
        ("libre", "a_faire", "non_pret")
    ] * 2
    assert {a["role"] for a in programme["affectables"]} == {"admin", "gouvernante", "femme_de_menage"}
    assert programme["curseur"] == 0 and hotel.menage.types_du_journal() == []


def test_parcours_avec_controle(hotel: Etablissement) -> None:
    ch = hotel.chambre
    assert hotel.menage.transition(ch, "en_cours")["debut_le"]
    assert hotel.menage.transition(ch, "prete", attendu=403)["code"] == "transition_interdite"
    finie = hotel.menage.transition(ch, "a_controler")
    assert finie["fin_le"] and finie["etat"] == "non_pret"
    hotel.menage.transition(ch, "a_faire", attendu=403)

    prete = hotel.gouvernante.transition(ch, "prete")
    assert prete["etat"] == "pret" and prete["controle_par"]["nom"] == "gouvernante azur"

    refaire = hotel.gouvernante.transition(ch, "a_faire", commentaire="Miroir à revoir")
    assert [refaire[c] for c in ("debut_le", "fin_le", "controle_le", "controle_par")] == [None] * 4

    changements = hotel.admin.get("evenements?type=fiche.statut_change")["elements"]
    assert [e["donnees"]["etat"] for e in changements] == ["non_pret", "non_pret", "pret", "non_pret"]
    assert changements[-1]["donnees"]["commentaire"] == "Miroir à revoir"
    assert changements[-1]["acteur"]["nom"] == "gouvernante azur"


def test_parcours_sans_controle(hotel: Etablissement) -> None:
    hotel.gouvernante.patch("", {"controle_obligatoire": False})
    hotel.menage.transition(hotel.chambre, "en_cours")
    prete = hotel.menage.transition(hotel.chambre, "prete")
    assert prete["etat"] == "pret" and prete["controle_le"] is None, "personne n'a contrôlé cette chambre"


@pytest.mark.parametrize("controle", [True, False])
def test_le_workflow_publie_est_celui_applique(hotel: Etablissement, controle: bool) -> None:
    hotel.gouvernante.patch("", {"controle_obligatoire": controle})
    for qui in (hotel.menage, hotel.maintenance, hotel.gouvernante):
        for etape in qui.get("workflow")["etapes"]:
            permises = {etape["principale"], *etape["autres"]} - {None}
            for vers in set(StatutMenage) - {etape["statut"]}:
                hotel.admin.transition(hotel.chambre, etape["statut"])
                qui.transition(hotel.chambre, vers, attendu=200 if vers in permises else 403)


def test_aucun_cul_de_sac() -> None:
    """Depuis tout statut, l'encadrement peut toujours avancer."""
    for statut in StatutMenage:
        for controle in (True, False):
            etapes = etapes_suivantes(RoleAcces.gouvernante, statut, controle_obligatoire=controle)
            assert etapes.principale and set(etapes.toutes) == set(StatutMenage) - {statut}


class TestRejeu:
    def test_meme_cle_meme_effet(self, hotel: Etablissement) -> None:
        premiere = hotel.menage.transition(hotel.chambre, "en_cours", cle="cle-unique-1")
        hotel.gouvernante.transition(hotel.chambre, "ne_pas_deranger")
        assert hotel.menage.transition(hotel.chambre, "en_cours", cle="cle-unique-1") == premiere
        assert hotel.menage.fiche(hotel.chambre)["statut"] == "ne_pas_deranger", "l'action n'est pas refaite"

        autre = hotel.menage.transition(hotel.chambre, "a_faire", cle="cle-unique-1", attendu=422)
        assert autre["code"] == "cle_idempotence_reutilisee"
        # Une clé appartient à celui qui l'a envoyée.
        hotel.gouvernante.transition(hotel.chambre, "en_cours", cle="cle-unique-1")

    def test_un_refus_n_est_pas_retenu(self, hotel: Etablissement) -> None:
        hotel.menage.transition(hotel.chambre, "prete", cle="cle-unique-2", attendu=403)
        hotel.gouvernante.patch("", {"controle_obligatoire": False})
        hotel.menage.transition(hotel.chambre, "en_cours")
        hotel.menage.transition(hotel.chambre, "prete", cle="cle-unique-2")

    def test_envois_simultanes(self, hotel: Etablissement) -> None:
        def envoyer(_: int) -> int:
            corps = {"chambre_id": hotel.chambre, "titre": "Fuite"}
            r = hotel.menage.client.post(
                f"/hotels/{hotel.id}/incidents",
                json=corps,
                headers={"Authorization": f"Bearer {hotel.menage.jeton}", "Idempotency-Key": "double-appui"},
            )
            return r.status_code

        with ThreadPoolExecutor(8) as fils:
            statuts = set(fils.map(envoyer, range(8)))
        assert statuts <= {201, 409}
        assert len(hotel.menage.get("incidents")["elements"]) == 1


class TestHorsLigne:
    def test_statut_change_entre_temps(self, hotel: Etablissement) -> None:
        hotel.gouvernante.transition(hotel.chambre, "refus_recouche")
        refus = hotel.menage.transition(hotel.chambre, "en_cours", depuis="a_faire", attendu=409)
        assert refus["code"] == "statut_inattendu" and refus["contexte"] == {"statut": "refus_recouche"}
        # Déjà dans l'état voulu : rien à refuser, rien à journaliser.
        avant = hotel.menage.types_du_journal()
        hotel.menage.transition(hotel.chambre, "refus_recouche", depuis="a_faire")
        assert hotel.menage.types_du_journal() == avant

    def test_heure_reelle(self, hotel: Etablissement) -> None:
        il_y_a_deux_heures = datetime.now(UTC) - timedelta(hours=2)
        fiche = hotel.menage.transition(hotel.chambre, "en_cours", effectue_le=il_y_a_deux_heures.isoformat())
        assert datetime.fromisoformat(fiche["debut_le"]) == il_y_a_deux_heures

        demain = datetime.now(UTC) + timedelta(days=1)
        fiche = hotel.menage.transition(hotel.chambre, "a_controler", effectue_le=demain.isoformat())
        assert datetime.fromisoformat(fiche["fin_le"]) <= datetime.now(UTC)
        hotel.menage.transition(hotel.chambre, "a_faire", effectue_le="2026-12-24T10:00:00", attendu=422)

    def test_travail_de_la_veille_sur_chambre_bloquee_ce_matin(self, hotel: Etablissement) -> None:
        hier = (jour_courant("Europe/Paris") - timedelta(days=1)).isoformat()
        hotel.gouvernante.put(f"chambres/{hotel.chambre}/hors-service", {"motif": "Travaux"})
        hotel.menage.transition(hotel.chambre, "en_cours", jour=hier)
        refus = hotel.menage.transition(hotel.chambre, "en_cours", jour=AUJOURD_HUI, attendu=409)
        assert refus["code"] == "chambre_hors_service"


class TestFiche:
    def test_tout_le_monde_ecrit_la_note(self, hotel: Etablissement) -> None:
        chemin = f"programmes/{JOUR}/fiches/{hotel.chambre}"
        assert hotel.menage.patch(chemin, {"note": "Manque un oreiller"})["note"] == "Manque un oreiller"
        hotel.menage.patch(chemin, {"note": "x", "prioritaire": True}, attendu=403)
        assert hotel.menage.fiche(hotel.chambre)["note"] == "Manque un oreiller"

    def test_effacer_et_valider_les_champs(self, hotel: Etablissement) -> None:
        chemin = f"programmes/{JOUR}/fiches/{hotel.chambre}"
        hotel.gouvernante.patch(chemin, {"categorie": "enchainement", "heure_depart": "11:00", "adultes": 2})
        fiche = hotel.gouvernante.patch(chemin, {"heure_depart": None})
        assert (fiche["heure_depart"], fiche["adultes"], fiche["categorie"]) == (None, 2, "enchainement")
        for faux in ({"heure_depart": "25:00"}, {"categorie": None}, {"adultes": -1}, {"inconnu": 1}):
            hotel.gouvernante.patch(chemin, faux, attendu=422)

    def test_nom_du_client(self, hotel: Etablissement) -> None:
        chemin = f"programmes/{JOUR}/fiches/{hotel.chambre}"
        assert hotel.gouvernante.patch(chemin, {"nom_client": "M. Dupont"})["nom_client"] == "M. Dupont"
        assert hotel.menage.fiche(hotel.chambre)["nom_client"] is None
        assert hotel.menage.patch(chemin, {"note": "ok"})["nom_client"] is None
        assert "Dupont" not in str(hotel.menage.get("evenements"))
        hotel.gouvernante.patch("", {"afficher_nom_client": True})
        assert hotel.menage.fiche(hotel.chambre)["nom_client"] == "M. Dupont"

    def test_affectation(self, hotel: Etablissement, voisin: Etablissement) -> None:
        chemin, lina = f"programmes/{JOUR}/affectations", hotel.ids["femme_de_menage"]
        corps = {"chambre_ids": [hotel.chambre, hotel.chambre_2], "affectee_a_id": lina}
        fiches = hotel.gouvernante.post(chemin, corps)
        assert [f["affectee_a"]["utilisateur_id"] for f in fiches] == [lina, lina]
        hotel.gouvernante.post(chemin, corps)
        assert hotel.gouvernante.types_du_journal() == ["fiche.affectee"] * 2, "refaire à l'identique ne dit rien"

        for exclu in (hotel.ids["maintenance"], voisin.ids["femme_de_menage"]):
            hotel.gouvernante.post(chemin, corps | {"affectee_a_id": exclu}, attendu=422)
        hotel.menage.post(chemin, corps, attendu=403)
        seule = {"affectee_a_id": None}
        assert hotel.gouvernante.patch(f"programmes/{JOUR}/fiches/{hotel.chambre}", seule)["affectee_a"] is None

    def test_affectations_simultanees(self, hotel: Etablissement) -> None:
        def affecter(i: int) -> None:
            chambres = [hotel.chambre, hotel.chambre_2][:: 1 if i % 2 else -1]
            qui = hotel.ids["femme_de_menage" if i % 2 else "gouvernante"]
            hotel.gouvernante.post(f"programmes/{JOUR}/affectations", {"chambre_ids": chambres, "affectee_a_id": qui})

        with ThreadPoolExecutor(6) as fils:
            list(fils.map(affecter, range(12)))
        a, b = (hotel.admin.fiche(c)["affectee_a"] for c in (hotel.chambre, hotel.chambre_2))
        assert a == b


class TestHorsService:
    def test_a_la_main(self, hotel: Etablissement) -> None:
        hotel.gouvernante.transition(hotel.chambre, "prete", jour=AUJOURD_HUI)
        chambre = hotel.gouvernante.put(f"chambres/{hotel.chambre}/hors-service", {"motif": "Peinture"})
        assert chambre["hors_service_motif"] == "Peinture" and chambre["hors_service_depuis"]
        assert hotel.admin.fiche(hotel.chambre, AUJOURD_HUI)["etat"] == "non_pret"

        assert hotel.maintenance.delete(f"chambres/{hotel.chambre}/hors-service")["hors_service"] is False
        fiche = hotel.admin.fiche(hotel.chambre, AUJOURD_HUI)
        assert (fiche["statut"], fiche["etat"]) == ("a_faire", "non_pret"), "à nettoyer après travaux"


class TestPms:
    def test_programme_pousse(self, hotel: Etablissement, pms: Appelant) -> None:
        chemin = f"programmes/{JOUR}"
        hotel.menage.transition(hotel.chambre, "en_cours")
        hotel.menage.patch(f"{chemin}/fiches/{hotel.chambre}", {"note": "Draps à changer"})
        hotel.gouvernante.patch(f"{chemin}/fiches/{hotel.chambre_2}", {"categorie": "recouche"})

        sejour = {"chambre_id": hotel.chambre, "categorie": "depart", "heure_depart": "11:00", "nom_client": "Durand"}
        fiches = {f["chambre_id"]: f for f in pms.put(chemin, {"fiches": [sejour]})["fiches"]}
        assert fiches[hotel.chambre]["source"] == "pms" and fiches[hotel.chambre]["nom_client"] == "Durand"
        assert fiches[hotel.chambre]["statut"] == "en_cours", "le travail de terrain est conservé"
        assert fiches[hotel.chambre]["note"] == "Draps à changer"
        assert fiches[hotel.chambre_2]["categorie"] == "libre", "absente de l'envoi, donc libre"

        curseur = pms.get(chemin)["curseur"]
        pms.put(chemin, {"fiches": [sejour]})
        assert pms.get("evenements", params={"apres": curseur})["elements"] == [], "envoi identique, rien à signaler"

    def test_verrou_du_programme(self, hotel: Etablissement, pms: Appelant) -> None:
        pms.put(f"programmes/{JOUR}", {"fiches": []})
        assert hotel.admin.get("")["programme_pilote"] is True
        chemin = f"programmes/{JOUR}/fiches/{hotel.chambre}"
        assert hotel.admin.patch(chemin, {"categorie": "depart"}, attendu=409)["code"] == "programme_pilote"
        hotel.admin.put(f"programmes/{JOUR}", {"fiches": []}, attendu=409)
        hotel.admin.patch(chemin, {"affectee_a_id": hotel.ids["femme_de_menage"], "note": "ok"})
        hotel.admin.patch("", {"programme_pilote": False})
        hotel.admin.patch(chemin, {"categorie": "depart"})

    def test_envois_incorrects(self, hotel: Etablissement, voisin: Etablissement, pms: Appelant) -> None:
        def fiche(chambre_id: int) -> dict:
            return {"chambre_id": chambre_id, "categorie": "depart"}

        pms.put(f"programmes/{JOUR}", {"fiches": [fiche(voisin.chambre)]}, attendu=422)
        pms.put(f"programmes/{JOUR}", {"fiches": [fiche(hotel.chambre)] * 2}, attendu=422)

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
        assert pms.types_du_journal(curseur) == []

        renommee = {"chambres": [ligne("a", "101 bis", 1)], "archiver_absentes": True}
        assert [c["nom"] for c in pms.put("chambres", renommee)] == ["101 bis", "102"]
        assert {c["nom"] for c in pms.put("chambres", envoi)} == {"101", "102", "201"}, "l'archivée revient"
        doublon = {"chambres": [ligne("a", "101", 1), ligne("c", "101", 1)]}
        assert pms.put("chambres", doublon, attendu=409)["code"] == "doublon"
