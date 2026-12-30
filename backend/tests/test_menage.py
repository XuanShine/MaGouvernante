"""Faire et vérifier les chambres, y compris quand les téléphones n'ont pas de réseau."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from conftest import JOUR, Appelant, Etablissement

from ma_gouvernante.regles import jour_courant

MAINTENANT = datetime.now(UTC).replace(microsecond=0)


def il_y_a(minutes: int) -> str:
    return (MAINTENANT - timedelta(minutes=minutes)).isoformat()


def heure(texte: str) -> datetime:
    return datetime.fromisoformat(texte)


@pytest.fixture(autouse=True)
def fiche(hotel: Etablissement) -> None:
    hotel.reception.preparer(hotel.chambre, type="depart")


def test_parcours_complet(hotel: Etablissement) -> None:
    ch = hotel.chambre
    commencee = hotel.menage.commencer(ch, attendu=201)
    assert (commencee["statut"], commencee["prete"]) == ("en_cours", False)
    assert commencee["menages"][0]["auteur"]["nom"] == "femme_de_menage azur" and commencee["menages"][0]["fin"] is None

    finie = hotel.menage.finir(ch, attendu=200)
    assert (finie["statut"], finie["prete"]) == ("faite", True), "la vérification est facultative"

    refaire = hotel.gouvernante.verifier(ch, False, note="Miroir à revoir", attendu=201)
    assert (refaire["fiche"]["statut"], refaire["fiche"]["prete"]) == ("a_refaire", False)
    assert refaire["verification"]["note"] == "Miroir à revoir"
    assert refaire["verification"]["auteur"]["nom"] == "gouvernante azur"

    hotel.menage.commencer(ch)
    assert hotel.menage.finir(ch)["statut"] == "faite"
    prete = hotel.gouvernante.verifier(ch, True)["fiche"]
    assert (prete["statut"], len(prete["menages"]), len(prete["verifications"])) == ("verifiee", 2, 2)

    assert [(x["action"], x["details"]["statut"], x["details"]["prete"]) for x in hotel.reception.historique()] == [
        ("fiche.creee", "a_faire", False),
        ("menage.commence", "en_cours", False),
        ("menage.fini", "faite", True),
        ("verification.faite", "a_refaire", False),
        ("menage.commence", "en_cours", False),
        ("menage.fini", "faite", True),
        ("verification.faite", "verifiee", True),
    ]


def test_deux_personnes_deux_menages(hotel: Etablissement) -> None:
    hotel.menage.commencer(hotel.chambre)
    assert len(hotel.menage.commencer(hotel.chambre)["menages"]) == 1, "déjà en cours, rien ne change"
    assert len(hotel.gouvernante.commencer(hotel.chambre)["menages"]) == 2
    assert hotel.menage.finir(hotel.chambre)["statut"] == "en_cours"
    assert hotel.gouvernante.finir(hotel.chambre)["statut"] == "faite"


def test_annuler(hotel: Etablissement) -> None:
    hotel.menage.commencer(hotel.chambre)
    hotel.gouvernante.commencer(hotel.chambre)
    assert len(hotel.menage.annuler(hotel.chambre)["menages"]) == 1, "seulement le mien"
    assert hotel.gouvernante.annuler(hotel.chambre)["statut"] == "a_faire"
    hotel.menage.annuler(hotel.chambre)
    assert hotel.menage.actions()[1:] == ["menage.commence"] * 2 + ["menage.annule"] * 2
    # Un ménage fini ne s'annule pas.
    hotel.menage.commencer(hotel.chambre)
    hotel.menage.finir(hotel.chambre)
    assert hotel.menage.annuler(hotel.chambre)["statut"] == "faite"


def test_refus(hotel: Etablissement) -> None:
    assert hotel.menage.finir(hotel.chambre, attendu=409)["code"] == "aucun_menage"
    hotel.menage.commencer(hotel.chambre_2, attendu=404)
    for qui in (hotel.reception, hotel.maintenance):
        for geste in (qui.commencer, qui.finir, qui.annuler):
            geste(hotel.chambre, attendu=403)
    for qui in (hotel.reception, hotel.maintenance, hotel.menage):
        qui.verifier(hotel.chambre, True, attendu=403)

    demain = (jour_courant("Europe/Paris") + timedelta(days=1)).isoformat()
    hotel.reception.preparer(hotel.chambre, jour=demain, type="depart")
    assert hotel.menage.commencer(hotel.chambre, jour=demain, attendu=409)["code"] == "jour_a_venir"
    hotel.gouvernante.verifier(hotel.chambre, True, jour=demain, attendu=409)


class TestVerification:
    def test_sans_menage(self, hotel: Etablissement) -> None:
        hotel.reception.preparer(hotel.chambre, type="ne_pas_faire")
        assert hotel.reception.fiche(hotel.chambre)["prete"] is None
        assert hotel.gouvernante.verifier(hotel.chambre, True)["fiche"]["prete"] is True

    def test_termine_les_menages_ouverts(self, hotel: Etablissement) -> None:
        hotel.menage.commencer(hotel.chambre, effectue_le=il_y_a(30))
        fiche = hotel.gouvernante.verifier(hotel.chambre, True, effectue_le=il_y_a(10))["fiche"]
        assert fiche["statut"] == "verifiee" and heure(fiche["menages"][0]["fin"]) == heure(il_y_a(10))
        fini = next(x for x in hotel.admin.historique() if x["action"] == "menage.fini")
        assert (fini["auteur"]["nom"], fini["details"]["personne"]) == ("gouvernante azur", "femme_de_menage azur")

        # Le téléphone de la femme de chambre retrouve le réseau : sa vraie heure de fin l'emporte.
        fiche = hotel.menage.finir(hotel.chambre, effectue_le=il_y_a(15))
        assert fiche["statut"] == "verifiee" and heure(fiche["menages"][0]["fin"]) == heure(il_y_a(15))
        fiche = hotel.menage.finir(hotel.chambre, effectue_le=il_y_a(5))
        assert heure(fiche["menages"][0]["fin"]) == heure(il_y_a(15)), "une fin ne recule pas"

    def test_ne_vaut_pas_pour_un_menage_plus_recent(self, hotel: Etablissement) -> None:
        hotel.menage.commencer(hotel.chambre, effectue_le=il_y_a(10))
        fiche = hotel.gouvernante.verifier(hotel.chambre, True, effectue_le=il_y_a(20))["fiche"]
        assert fiche["statut"] == "en_cours" and fiche["menages"][0]["fin"] is None

    def test_signalements_joints(self, hotel: Etablissement) -> None:
        joints = [{"note": "Joint de douche noirci"}, {"note": "Fenêtre bloquée", "urgent": True}]
        reponse = hotel.gouvernante.verifier(hotel.chambre, True, signalements=joints, cle="verification-1")
        ids = reponse["verification"]["signalement_ids"]
        assert len(ids) == 2 and reponse["fiche"]["verifications"][0]["signalement_ids"] == ids
        assert hotel.gouvernante.verifier(hotel.chambre, True, signalements=joints, cle="verification-1") == reponse
        signalements = [hotel.menage.get(f"signalements/{i}") for i in ids]
        assert [(x["note"], x["urgent"], x["chambre_nom"]) for x in signalements] == [
            ("Joint de douche noirci", False, "101"),
            ("Fenêtre bloquée", True, "101"),
        ]
        assert {x["verification_id"] for x in signalements} == {reponse["verification"]["id"]}
        assert reponse["fiche"]["statut"] == "verifiee", "même urgent, un signalement ne bloque pas la chambre"
        hotel.gouvernante.verifier(hotel.chambre, True, signalements=[{"note": " "}], attendu=422)


class TestRejeu:
    def test_meme_cle_meme_effet(self, hotel: Etablissement) -> None:
        premiere = hotel.menage.commencer(hotel.chambre, cle="cle-unique-1")
        hotel.menage.finir(hotel.chambre)
        assert hotel.menage.commencer(hotel.chambre, cle="cle-unique-1") == premiere
        assert hotel.menage.fiche(hotel.chambre)["statut"] == "faite", "l'action n'est pas refaite"

        autre = hotel.menage.finir(hotel.chambre, cle="cle-unique-1", attendu=422)
        assert autre["code"] == "cle_idempotence_reutilisee"
        # Une clé appartient à celui qui l'a envoyée.
        hotel.gouvernante.commencer(hotel.chambre, cle="cle-unique-1")

    def test_un_refus_n_est_pas_retenu(self, hotel: Etablissement) -> None:
        hotel.menage.finir(hotel.chambre, cle="cle-unique-2", attendu=409)
        hotel.menage.commencer(hotel.chambre)
        hotel.menage.finir(hotel.chambre, cle="cle-unique-2")

    @pytest.mark.parametrize("cle", ["double-appui", None])
    def test_envois_simultanes(self, hotel: Etablissement, cle: str | None) -> None:
        def envoyer(_: int) -> int:
            entetes = {"Authorization": f"Bearer {hotel.menage.jeton}"} | ({"Idempotency-Key": cle} if cle else {})
            chemin = f"/hotels/{hotel.id}/programmes/{JOUR}/fiches/{hotel.chambre}/menages"
            return hotel.menage.client.post(chemin, json={}, headers=entetes).status_code

        with ThreadPoolExecutor(8) as fils:
            statuts = set(fils.map(envoyer, range(8)))
        assert statuts <= {201, 409} if cle else statuts == {201}
        assert len(hotel.menage.fiche(hotel.chambre)["menages"]) == 1


def test_heure_reelle(hotel: Etablissement) -> None:
    fiche = hotel.menage.commencer(hotel.chambre, effectue_le=il_y_a(120))
    assert heure(fiche["menages"][0]["debut"]) == heure(il_y_a(120))
    assert heure(hotel.admin.historique()[-1]["cree_le"]) == heure(il_y_a(120))

    demain = datetime.now(UTC) + timedelta(days=1)
    fiche = hotel.menage.finir(hotel.chambre, effectue_le=demain.isoformat())
    assert heure(fiche["menages"][0]["fin"]) <= datetime.now(UTC)
    hotel.menage.commencer(hotel.chambre, effectue_le="2026-12-24T10:00:00", attendu=422)

    # Un téléphone mal réglé ne finit pas avant d'avoir commencé.
    hotel.gouvernante.commencer(hotel.chambre, effectue_le=il_y_a(10))
    fiche = hotel.gouvernante.finir(hotel.chambre, effectue_le=il_y_a(20))
    assert fiche["menages"][-1]["debut"] == fiche["menages"][-1]["fin"]


def test_changer_le_type_apres_coup(hotel: Etablissement, pms: Appelant) -> None:
    """Le client part après sa recouche : la chambre reste « faite » tant que la gouvernante ne dit rien."""
    hotel.menage.commencer(hotel.chambre)
    hotel.menage.finir(hotel.chambre)
    assert hotel.reception.preparer(hotel.chambre, type="depart", parti=True)["statut"] == "faite"
    assert hotel.gouvernante.verifier(hotel.chambre, False)["fiche"]["statut"] == "a_refaire"
