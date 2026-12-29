"""Structure, pastilles, incidents, photos, journal."""

import json
import socket
import threading
import time
from collections.abc import Iterator
from io import BytesIO

import httpx2 as httpx
import pytest
import uvicorn
from conftest import JOUR, Appelant, Etablissement
from PIL import Image

from ma_gouvernante.config import lire_reglages
from ma_gouvernante.db import moteur
from ma_gouvernante.main import PREFIXE, creer_app
from ma_gouvernante.routes import journal
from ma_gouvernante.workflow import jour_courant


class TestStructure:
    def test_etages(self, hotel: Etablissement) -> None:
        etage = hotel.gouvernante.post("etages", {"numero": 2, "libelle": "2e"}, attendu=201)
        assert hotel.gouvernante.post("etages", {"numero": 2, "libelle": "x"}, attendu=409)["code"] == "doublon"
        hotel.gouvernante.patch(f"etages/{etage['id']}", {"numero": 1}, attendu=409)
        hotel.gouvernante.delete(f"etages/{etage['id']}", attendu=204)
        (premier,) = hotel.menage.get("etages")
        assert hotel.gouvernante.delete(f"etages/{premier['id']}", attendu=409)["code"] == "etage_non_vide"

    def test_chambres(self, hotel: Etablissement, voisin: Etablissement) -> None:
        etage_id = hotel.menage.get("etages")[0]["id"]
        corps = {"etage_id": etage_id, "nom": " 103 ", "lits": "1 lit 160", "equipements": ["douche", " "]}
        chambre = hotel.gouvernante.post("chambres", corps, attendu=201)
        assert (chambre["nom"], chambre["equipements"]) == ("103", ["douche"])
        hotel.gouvernante.post("chambres", corps, attendu=409)
        hotel.gouvernante.post(
            "chambres", corps | {"nom": "9", "etage_id": voisin.admin.get("etages")[0]["id"]}, attendu=422
        )
        assert hotel.gouvernante.patch(f"chambres/{chambre['id']}", {"lits": None})["lits"] is None

        hotel.gouvernante.patch(f"chambres/{chambre['id']}", {"archivee": True})
        assert [c["nom"] for c in hotel.menage.get("chambres")] == ["101", "102"]
        assert [c["nom"] for c in hotel.menage.get("chambres?archivees=true")] == ["101", "102", "103"]
        hotel.menage.transition(chambre["id"], "en_cours", attendu=404)
        # Son nom est libre ; du coup elle ne peut plus revenir telle quelle.
        hotel.gouvernante.post("chambres", corps, attendu=201)
        hotel.gouvernante.patch(f"chambres/{chambre['id']}", {"archivee": False}, attendu=409)

    def test_ordre_de_parcours(self, hotel: Etablissement) -> None:
        etage = hotel.admin.post("etages", {"numero": -1, "libelle": "Jardin"}, attendu=201)["id"]
        for nom, ordre in (("10", 0), ("2", 0), ("Suite 3", 0), ("2 bis", 0), ("1", 5)):
            hotel.admin.post("chambres", {"etage_id": etage, "nom": nom, "ordre": ordre}, attendu=201)
        noms = [c["nom"] for c in hotel.admin.get("chambres")]
        assert noms[:5] == ["2", "2 bis", "10", "Suite 3", "1"]


class TestPastilles:
    def test_scan(self, hotel: Etablissement, voisin: Etablissement) -> None:
        pastille = hotel.gouvernante.post("pastilles", {"chambre_id": hotel.chambre, "emplacement": "Porte"})
        assert pastille["url"] == f"https://menage.test/t/{pastille['jeton']}"

        demande = {"jeton": pastille["jeton"]}
        scan = hotel.menage.post("/scans", demande, cle="scan-0001", attendu=201)
        assert (scan["hotel_id"], scan["chambre_id"], scan["chambre_nom"]) == (hotel.id, hotel.chambre, "101")
        assert hotel.menage.post("/scans", demande, cle="scan-0001", attendu=201) == scan
        assert hotel.menage.types_du_journal() == ["chambre.scannee"]
        assert hotel.menage.fiche(hotel.chambre, scan["jour"])["statut"] == "a_faire", "scanner ne change rien"

        voisin.admin.post("/scans", demande, attendu=404)
        hotel.menage.client.cookies.clear()
        assert hotel.menage.client.post("/scans", json=demande).status_code == 401

        hotel.menage.transition(hotel.chambre, "en_cours", jeton_pastille=pastille["jeton"])
        hotel.menage.transition(hotel.chambre_2, "en_cours", jeton_pastille=pastille["jeton"])
        changements = hotel.menage.get("evenements?type=fiche.statut_change")["elements"]
        assert [e["donnees"]["via_pastille"] for e in changements] == [True, False], "pastille d'une autre porte"

        hotel.gouvernante.delete(f"pastilles/{pastille['id']}", attendu=204)
        hotel.menage.post("/scans", demande, attendu=404)
        assert hotel.menage.get("pastilles") == []


def _image(mode: str = "RGB", taille: tuple[int, int] = (3000, 1500), format_: str = "PNG", **options) -> bytes:
    flux = BytesIO()
    Image.new(mode, taille, "red").save(flux, format_, **options)
    return flux.getvalue()


class TestIncidents:
    @staticmethod
    def signaler(qui: Appelant, chambre_id: int, gravite: str = "bloquant", titre: str = "Fuite") -> dict:
        corps = {"chambre_id": chambre_id, "titre": titre, "gravite": gravite, "categorie": "plomberie"}
        return qui.post("incidents", corps, attendu=201)

    def test_bloquer_puis_debloquer(self, hotel: Etablissement) -> None:
        aujourd_hui = jour_courant("Europe/Paris").isoformat()
        hotel.menage.transition(hotel.chambre, "en_cours", jour=aujourd_hui)
        premier = self.signaler(hotel.menage, hotel.chambre)
        second = self.signaler(hotel.menage, hotel.chambre, titre="Vitre cassée")
        assert premier["signale_par"]["nom"] == "femme_de_menage azur"
        chambre = hotel.menage.get(f"chambres/{hotel.chambre}")
        assert (chambre["hors_service"], chambre["hors_service_motif"]) == (True, "Fuite")
        assert hotel.menage.fiche(hotel.chambre, aujourd_hui)["incidents_ouverts"] == 2

        hotel.menage.patch(f"incidents/{premier['id']}", {"statut": "resolu"}, attendu=403)
        clos = hotel.maintenance.patch(f"incidents/{premier['id']}", {"statut": "resolu"})
        assert clos["clos_le"] and clos["clos_par"]["nom"] == "maintenance azur"
        assert hotel.menage.get(f"chambres/{hotel.chambre}")["hors_service"] is True, "la vitre est toujours cassée"

        hotel.maintenance.patch(f"incidents/{second['id']}", {"gravite": "mineur"})
        assert hotel.menage.get(f"chambres/{hotel.chambre}")["hors_service"] is False
        assert hotel.menage.fiche(hotel.chambre, aujourd_hui)["statut"] == "a_faire"

        rouvert = hotel.maintenance.patch(f"incidents/{premier['id']}", {"statut": "ouvert"})
        assert rouvert["clos_le"] is None
        assert hotel.menage.get(f"chambres/{hotel.chambre}")["hors_service"] is True

    def test_une_decision_manuelle_l_emporte(self, hotel: Etablissement) -> None:
        hotel.gouvernante.put(f"chambres/{hotel.chambre}/hors-service", {"motif": "Travaux"})
        incident = self.signaler(hotel.menage, hotel.chambre)
        hotel.maintenance.patch(f"incidents/{incident['id']}", {"statut": "resolu"})
        chambre = hotel.menage.get(f"chambres/{hotel.chambre}")
        assert (chambre["hors_service"], chambre["hors_service_motif"]) == (True, "Travaux")

        incident = self.signaler(hotel.menage, hotel.chambre_2)
        hotel.gouvernante.delete(f"chambres/{hotel.chambre_2}/hors-service")
        suivi = hotel.gouvernante.get(f"incidents/{incident['id']}")
        assert (suivi["statut"], suivi["gravite"]) == ("ouvert", "majeur")

    def test_liste_filtree_et_paginee(self, hotel: Etablissement) -> None:
        ids = [self.signaler(hotel.menage, hotel.chambre, "mineur", f"n°{i}")["id"] for i in range(5)]
        hotel.maintenance.patch(f"incidents/{ids[0]}", {"statut": "ignore"})
        hotel.maintenance.patch(f"incidents/{ids[1]}", {"statut": "en_cours"})

        vus, avant = [], None
        while True:
            suite = {"avant": avant} if avant else {}
            page = hotel.menage.get("incidents", params={"statut": ["ouvert", "en_cours"], "limite": 3} | suite)
            vus += [i["id"] for i in page["elements"]]
            if (avant := page["suivant"]) is None:
                break
        assert vus == ids[:0:-1]
        assert hotel.menage.get(f"incidents?chambre_id={hotel.chambre_2}")["elements"] == []

    def test_hors_chambre(self, hotel: Etablissement, voisin: Etablissement) -> None:
        etage = hotel.menage.get("etages")[0]["id"]
        depart = hotel.menage.get("evenements")["curseur"]
        couloir = {"lieu": " Couloir ", "etage_id": etage, "titre": "Ampoule grillée", "gravite": "bloquant"}
        incident = hotel.menage.post("incidents", couloir, attendu=201)
        assert incident["emplacement"] == "Couloir, 1er étage"
        assert (incident["chambre_id"], incident["lieu"], incident["etage_id"]) == (None, "Couloir", etage)
        accueil = hotel.menage.post("incidents", {"lieu": "Réception", "titre": "Porte bloquée"}, attendu=201)
        assert accueil["emplacement"] == "Réception"
        dans_une_chambre = self.signaler(hotel.menage, hotel.chambre, "mineur")
        assert (dans_une_chambre["emplacement"], dans_une_chambre["lieu"]) == ("Chambre 101", None)

        # Il se suit comme les autres, mais ne touche à aucune chambre, même bloquant.
        for statut in ("resolu", "ouvert"):
            hotel.maintenance.patch(f"incidents/{incident['id']}", {"statut": statut})
        programme = hotel.menage.get(f"programmes/{JOUR}")
        assert [c["hors_service"] for c in programme["chambres"]] == [False, False]
        assert [f["incidents_ouverts"] for f in programme["fiches"]] == [1, 0]
        traces = hotel.menage.get(f"evenements?apres={depart}")["elements"]
        assert [(e["type"], e["chambre_id"], e["donnees"]["emplacement"]) for e in traces] == [
            ("incident.signale", None, "Couloir, 1er étage"),
            ("incident.signale", None, "Réception"),
            ("incident.signale", hotel.chambre, "Chambre 101"),
            ("incident.modifie", None, "Couloir, 1er étage"),
            ("incident.modifie", None, "Couloir, 1er étage"),
        ]
        assert [i["id"] for i in hotel.menage.get(f"incidents?chambre_id={hotel.chambre}")["elements"]] == [
            dans_une_chambre["id"]
        ]

        ailleurs = voisin.menage.get("etages")[0]["id"]
        for corps, champ in (
            ({}, "lieu"),
            ({"lieu": "  "}, "lieu"),
            ({"etage_id": etage}, "lieu"),
            ({"chambre_id": hotel.chambre, "lieu": "Couloir"}, "lieu"),
            ({"chambre_id": hotel.chambre, "etage_id": etage}, "etage_id"),
            ({"lieu": "Couloir", "etage_id": ailleurs}, "etage_id"),
        ):
            refus = hotel.menage.post("incidents", {"titre": "X"} | corps, attendu=422)
            assert [e["champ"] for e in refus["erreurs"]] == [champ], corps

    def test_supprimer_un_etage_garde_ses_incidents(self, hotel: Etablissement) -> None:
        etage = hotel.admin.post("etages", {"numero": -1, "libelle": "Sous-sol"}, attendu=201)["id"]
        incident = hotel.menage.post("incidents", {"lieu": "Lingerie", "etage_id": etage, "titre": "Fuite"})
        hotel.admin.delete(f"etages/{etage}", attendu=204)
        assert hotel.menage.get(f"incidents/{incident['id']}")["emplacement"] == "Lingerie"

    def test_photos(self, hotel: Etablissement, voisin: Etablissement) -> None:
        incident = self.signaler(hotel.menage, hotel.chambre, "mineur")
        chemin = f"incidents/{incident['id']}/photos"

        def envoyer(contenu: bytes, **options) -> dict:
            return hotel.menage.appeler("POST", chemin, files={"fichier": ("p", contenu)}, **options)

        exif = Image.Exif()
        exif[0x0112] = 6  # photo prise téléphone tourné
        photo = envoyer(_image(format_="JPEG", exif=exif), attendu=201, cle="photo-0001")
        assert envoyer(_image(), attendu=201, cle="photo-0001") == photo, "un renvoi ne crée pas de doublon"
        envoyer(_image("LA", (10, 10)), attendu=201)

        recue = hotel.maintenance.get(photo["url"].removeprefix(PREFIXE))
        image = Image.open(BytesIO(recue.content))
        assert (image.format, image.size, len(image.getexif())) == ("WEBP", (800, 1600), 0)
        assert len(hotel.menage.get(f"incidents/{incident['id']}")["photos"]) == 2

        assert envoyer(b"pas une image", attendu=422)["code"] == "photo_invalide"
        assert envoyer(b"0" * (10 * 1024 * 1024 + 1), attendu=413)["code"] == "photo_trop_lourde"
        assert len(list(lire_reglages().MEDIA_DIR.rglob("*.webp"))) == 2, "aucun fichier orphelin"

        voisin.admin.get(photo["url"].removeprefix(PREFIXE), attendu=404)
        voisin.admin.get(f"photos/{photo['id']}", attendu=404)


class TestJournal:
    def test_curseur_et_historique(self, hotel: Etablissement, voisin: Etablissement) -> None:
        voisin.admin.transition(voisin.chambre, "en_cours")
        for statut in ("en_cours", "a_faire", "en_cours"):
            hotel.menage.transition(hotel.chambre, statut)
        hotel.menage.transition(hotel.chambre_2, "en_cours")

        page = hotel.admin.get("evenements?limite=3")
        assert len(page["elements"]) == 3 and page["curseur"] == page["elements"][-1]["id"]
        reste = hotel.admin.get("evenements", params={"apres": page["curseur"]})
        assert [e["chambre_id"] for e in reste["elements"]] == [hotel.chambre_2]

        # Filtré, le curseur avance quand même au-delà de ce qui a été écarté.
        filtre = hotel.admin.get("evenements?type=incident.signale")
        assert filtre["elements"] == [] and filtre["curseur"] == reste["curseur"]
        assert hotel.admin.get(f"programmes/{JOUR}")["curseur"] == reste["curseur"]

        recent = hotel.menage.get(f"chambres/{hotel.chambre}/historique?limite=2")
        ancien = hotel.menage.get(f"chambres/{hotel.chambre}/historique", params={"avant": recent["suivant"]})
        assert [e["donnees"]["nouveau"] for e in recent["elements"]] == ["en_cours", "a_faire"]
        assert len(ancien["elements"]) == 1 and ancien["suivant"] is None


@pytest.fixture
def serveur() -> Iterator[str]:
    """Un vrai serveur : le client de test ne sait pas lire un flux qui ne finit pas."""
    with socket.socket() as prise:
        prise.bind(("127.0.0.1", 0))
        port = prise.getsockname()[1]
    config = uvicorn.Config(creer_app(), port=port, log_level="warning", timeout_graceful_shutdown=1)
    instance = uvicorn.Server(config)
    fil = threading.Thread(target=instance.run)
    fil.start()
    while not instance.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}{PREFIXE}"
    instance.should_exit = True
    fil.join()


class TestFlux:
    @staticmethod
    def attendre_connexions_rendues() -> None:
        """Le flux relit le journal par à-coups ; entre deux lectures, il ne doit garder aucune connexion."""
        limite = time.monotonic() + 3
        while moteur().pool.checkedout():
            assert time.monotonic() < limite, "un flux ouvert garde une connexion à la base"
            time.sleep(0.01)

    @staticmethod
    def lire(serveur: str, qui: Appelant, nombre: int, action=None, **options) -> list[dict]:
        entetes = {"Authorization": f"Bearer {qui.jeton}"} | options.pop("headers", {})
        adresse = f"{serveur}/hotels/{qui.hotel_id}/evenements/flux"
        recus = []
        with httpx.stream("GET", adresse, headers=entetes, timeout=10, **options) as flux:
            assert flux.status_code == 200 and flux.headers["content-type"].startswith("text/event-stream")
            for ligne in flux.iter_lines():
                if ligne.startswith(":") and action:
                    TestFlux.attendre_connexions_rendues()
                    action()
                    action = None
                if ligne.startswith("data:"):
                    recus.append(json.loads(ligne[5:]))
                    if len(recus) == nombre:
                        break
        return recus

    def test_direct_et_reprise(self, hotel: Etablissement, voisin: Etablissement, serveur: str) -> None:
        hotel.menage.transition(hotel.chambre, "en_cours")

        def action() -> None:
            voisin.menage.transition(voisin.chambre, "en_cours")
            hotel.menage.transition(hotel.chambre, "a_controler")

        debut = time.monotonic()
        (direct,) = self.lire(serveur, hotel.gouvernante, 1, action)
        assert time.monotonic() - debut < journal.RELECTURE_S / 3, "le signal doit arriver, pas la relecture"
        assert direct["donnees"]["nouveau"] == "a_controler", "ni le passé, ni l'hôtel voisin"

        tous = self.lire(serveur, hotel.gouvernante, 2, params={"apres": 0})
        assert [e["donnees"]["nouveau"] for e in tous] == ["en_cours", "a_controler"]
        reprise = {"Last-Event-ID": str(tous[0]["id"])}
        assert self.lire(serveur, hotel.gouvernante, 1, params={"apres": 0}, headers=reprise) == [tous[1]]

    def test_acces(self, hotel: Etablissement, serveur: str) -> None:
        assert httpx.get(f"{serveur}/hotels/{hotel.id}/evenements/flux").status_code == 401
