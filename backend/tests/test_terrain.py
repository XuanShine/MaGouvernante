"""Structure, signalements, photos, historique."""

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
from ma_gouvernante.routes import historique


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
        hotel.admin.preparer(chambre["id"], type="depart", attendu=404)
        # Son nom est libre ; du coup elle ne peut plus revenir telle quelle.
        hotel.gouvernante.post("chambres", corps, attendu=201)
        hotel.gouvernante.patch(f"chambres/{chambre['id']}", {"archivee": False}, attendu=409)

    def test_ordre_de_parcours(self, hotel: Etablissement) -> None:
        etage = hotel.admin.post("etages", {"numero": -1, "libelle": "Jardin"}, attendu=201)["id"]
        for nom, ordre in (("10", 0), ("2", 0), ("Suite 3", 0), ("2 bis", 0), ("1", 5)):
            hotel.admin.post("chambres", {"etage_id": etage, "nom": nom, "ordre": ordre}, attendu=201)
        noms = [c["nom"] for c in hotel.admin.get("chambres")]
        assert noms[:5] == ["2", "2 bis", "10", "Suite 3", "1"]

    def test_ranger_un_etage(self, hotel: Etablissement, voisin: Etablissement) -> None:
        etage = hotel.admin.post("etages", {"numero": 2, "libelle": "2e"}, attendu=201)["id"]

        def creer(nom: str, **corps) -> int:
            return hotel.gouvernante.post("chambres", {"etage_id": etage, "nom": nom, **corps}, attendu=201)["id"]

        def noms(archivees: str = "") -> list[str]:
            return [c["nom"] for c in hotel.menage.get(f"chambres{archivees}") if c["etage_id"] == etage]

        a, c, b = creer("201"), creer("203"), creer("202")
        assert noms() == ["201", "202", "203"], "par numéro tant que rien n'est rangé"
        hotel.gouvernante.patch(f"chambres/{b}", {"archivee": True})

        avant = len(hotel.admin.actions())
        rangees = hotel.gouvernante.put(f"etages/{etage}/ordre", {"chambres": [c, a]})
        assert [x["nom"] for x in rangees] == noms() == ["203", "201"]
        assert noms("?archivees=true") == ["203", "201", "202"], "l'archivée suit"
        hotel.gouvernante.put(f"etages/{etage}/ordre", {"chambres": [c, a]})
        assert hotel.admin.actions()[avant:] == ["structure.modifiee"], "même ordre, rien à signaler"
        assert hotel.menage.get(f"programmes/{JOUR}")["chambres"][-2]["nom"] == "203"

        creer("200")
        assert noms() == ["203", "201", "200"], "une nouvelle ne passe pas devant un étage rangé"
        hotel.gouvernante.patch(f"chambres/{hotel.chambre}", {"etage_id": etage})
        assert noms() == ["203", "201", "200", "101"], "une chambre qui change d'étage non plus"
        hotel.gouvernante.patch(f"chambres/{hotel.chambre}", {"etage_id": etage, "notes": "x"})
        hotel.gouvernante.put(f"etages/{etage}/ordre", {"chambres": [hotel.chambre]})
        assert noms() == ["101", "203", "201", "200"], "celles qu'on ne cite pas suivent"

        for faux in ([a, a], [a, 9999], [voisin.chambre]):
            hotel.gouvernante.put(f"etages/{etage}/ordre", {"chambres": faux}, attendu=422)
        ailleurs = voisin.admin.get("etages")[0]["id"]
        hotel.gouvernante.put(f"etages/{ailleurs}/ordre", {"chambres": []}, attendu=404)
        for qui in (hotel.menage, hotel.maintenance):
            qui.put(f"etages/{etage}/ordre", {"chambres": [a]}, attendu=403)
        assert noms() == ["101", "203", "201", "200"]

    def test_plusieurs_chambres_a_la_fois(self, hotel: Etablissement, voisin: Etablissement) -> None:
        etage = hotel.admin.post("etages", {"numero": 2, "libelle": "2e"}, attendu=201)["id"]

        def creer(*noms: str, attendu: int = 201, **corps) -> list | dict:
            corps = {"etage_id": etage, "noms": list(noms)} | corps
            return hotel.gouvernante.post("chambres/lot", corps, attendu=attendu)

        def noms() -> list[str]:
            return [c["nom"] for c in hotel.menage.get("chambres") if c["etage_id"] == etage]

        avant = len(hotel.admin.actions())
        creees = creer("203", " 201 ", "202", type="Double", equipements=["Douche", " "], duree_depart_min=30)
        assert [(c["nom"], c["type"], c["equipements"], c["duree_depart_min"]) for c in creees] == [
            (nom, "Double", ["Douche"], 30) for nom in ("203", "201", "202")
        ]
        assert hotel.admin.actions()[avant:] == ["structure.modifiee"]
        assert noms() == ["201", "202", "203"]

        refus = creer("204", "101", "202", attendu=409)
        assert refus["code"] == "doublon" and "101, 202" in refus["detail"]
        assert noms() == ["201", "202", "203"], "toutes ou aucune"
        for faux in ([], ["204", "204"], ["204", " "], [str(n) for n in range(300, 501)]):
            creer(*faux, attendu=422)
        creer("204", etage_id=voisin.admin.get("etages")[0]["id"], attendu=422)
        hotel.menage.post("chambres/lot", {"etage_id": etage, "noms": ["204"]}, attendu=403)

        a, b, c = (x["id"] for x in creees)
        hotel.gouvernante.put(f"etages/{etage}/ordre", {"chambres": [a, b, c]})
        creer("210", "205")
        assert noms() == ["203", "201", "202", "210", "205"], "à la fin d'un étage rangé, dans l'ordre donné"


def _image(mode: str = "RGB", taille: tuple[int, int] = (3000, 1500), format_: str = "PNG", **options) -> bytes:
    flux = BytesIO()
    Image.new(mode, taille, "red").save(flux, format_, **options)
    return flux.getvalue()


class TestSignalements:
    @staticmethod
    def signaler(qui: Appelant, note: str = "Fuite", **corps) -> dict:
        return qui.post("signalements", {"note": note, **corps}, attendu=201)

    def test_toute_l_equipe_signale(self, hotel: Etablissement) -> None:
        for qui in (hotel.admin, hotel.gouvernante, hotel.reception, hotel.menage, hotel.maintenance):
            signalement = self.signaler(qui, " Fuite sous le lavabo ", chambre_id=hotel.chambre)
            assert (signalement["note"], signalement["chambre_nom"]) == ("Fuite sous le lavabo", "101")
        assert signalement["auteur"]["nom"] == "maintenance azur"
        assert (signalement["urgent"], signalement["resolu_le"], signalement["verification_id"]) == (False, None, None)
        for faux in ({}, {"note": "  "}, {"note": "x", "lieu": "Couloir"}):
            hotel.menage.post("signalements", faux, attendu=422)

    def test_hors_d_une_chambre(self, hotel: Etablissement) -> None:
        couloir = self.signaler(hotel.menage, "Couloir du 1er : ampoule grillée", urgent=True)
        assert (couloir["chambre_id"], couloir["chambre_nom"]) == (None, None)
        (trace,) = hotel.admin.historique()
        assert (trace["action"], trace["chambre_id"], trace["signalement_id"]) == (
            "signalement.cree",
            None,
            couloir["id"],
        )
        assert trace["details"] == {"note": "Couloir du 1er : ampoule grillée", "urgent": True}

    def test_resoudre_et_rouvrir(self, hotel: Etablissement) -> None:
        chemin = f"signalements/{self.signaler(hotel.menage, chambre_id=hotel.chambre)['id']}"
        for qui in (hotel.menage, hotel.reception):
            qui.patch(chemin, {"resolu": True}, attendu=403)
        resolu = hotel.maintenance.patch(chemin, {"resolu": True})
        assert resolu["resolu_le"] and resolu["resolu_par"]["nom"] == "maintenance azur"
        assert hotel.gouvernante.patch(chemin, {"resolu": True}) == resolu, "déjà résolu, rien ne change"
        rouvert = hotel.gouvernante.patch(chemin, {"resolu": False, "note": "Fuite revenue", "urgent": True})
        assert (rouvert["resolu_le"], rouvert["resolu_par"], rouvert["note"]) == (None, None, "Fuite revenue")
        assert hotel.admin.actions() == [
            "signalement.cree",
            "signalement.resolu",
            "signalement.modifie",
            "signalement.rouvert",
        ]

    def test_ajouter_une_note(self, hotel: Etablissement, voisin: Etablissement) -> None:
        signalement = self.signaler(hotel.menage, chambre_id=hotel.chambre)
        chemin = f"signalements/{signalement['id']}/notes"
        assert signalement["notes"] == []
        noter = {"note": " Pièce commandée "}
        note = hotel.maintenance.post(chemin, noter, cle="note-0001", attendu=201)
        assert hotel.maintenance.post(chemin, noter, cle="note-0001", attendu=201) == note, "un renvoi n'ajoute rien"
        assert [(n["note"], n["auteur"]["nom"]) for n in note["notes"]] == [("Pièce commandée", "maintenance azur")]
        assert (note["note"], note["resolu_le"]) == ("Fuite", None)
        for qui in (hotel.reception, hotel.menage, hotel.gouvernante, hotel.admin):
            qui.post(chemin, {"note": "Vu"}, attendu=201)
        (lu,) = hotel.menage.get(f"programmes/{JOUR}")["signalements"]
        assert [n["note"] for n in lu["notes"]] == ["Pièce commandée"] + ["Vu"] * 4

        for faux in ({}, {"note": "  "}, {"note": "x", "resolu": None}, {"note": "x" * 2001}):
            hotel.maintenance.post(chemin, faux, attendu=422)
        voisin.admin.post(chemin, {"note": "x"}, attendu=404)

    def test_regler_avec_une_note(self, hotel: Etablissement) -> None:
        numero = self.signaler(hotel.menage, chambre_id=hotel.chambre)["id"]
        chemin = f"signalements/{numero}/notes"
        for qui in (hotel.menage, hotel.reception):
            qui.post(chemin, {"note": "Fait", "resolu": True}, attendu=403)
        assert hotel.menage.get(f"signalements/{numero}")["notes"] == [], "refusé en entier"

        regle = hotel.maintenance.post(chemin, {"note": "Joint changé", "resolu": True}, attendu=201)
        assert regle["resolu_le"] and regle["resolu_par"]["nom"] == "maintenance azur"
        assert [n["note"] for n in regle["notes"]] == ["Joint changé"]
        encore = hotel.menage.post(chemin, {"note": "Merci"}, attendu=201)
        assert encore["resolu_le"] == regle["resolu_le"], "une note seule ne rouvre pas"
        rouvert = hotel.gouvernante.post(chemin, {"note": "Ça fuit encore", "resolu": False}, attendu=201)
        assert (rouvert["resolu_le"], len(rouvert["notes"])) == (None, 3)

        assert hotel.admin.actions() == [
            "signalement.cree",
            "signalement.note",
            "signalement.resolu",
            "signalement.note",
            "signalement.note",
            "signalement.rouvert",
        ]
        assert hotel.admin.historique()[1]["details"] == {"note": "Fuite", "urgent": False, "ajout": "Joint changé"}

    def test_dans_le_programme(self, hotel: Etablissement) -> None:
        ancien, urgent, resolu, recent = (
            self.signaler(hotel.menage, nom, urgent=nom == "urgent")["id"]
            for nom in ("ancien", "urgent", "résolu", "récent")
        )
        hotel.maintenance.patch(f"signalements/{resolu}", {"resolu": True})
        assert [x["id"] for x in hotel.menage.get(f"programmes/{JOUR}")["signalements"]] == [urgent, recent, ancien]

    def test_liste_filtree_et_paginee(self, hotel: Etablissement) -> None:
        ids = [self.signaler(hotel.menage, f"n°{i}", chambre_id=hotel.chambre)["id"] for i in range(5)]
        hotel.maintenance.patch(f"signalements/{ids[0]}", {"resolu": True})

        vus, avant = [], None
        while True:
            suite = {"avant": avant} if avant else {}
            page = hotel.menage.get("signalements", params={"resolu": False, "limite": 3} | suite)
            vus += [x["id"] for x in page["elements"]]
            if (avant := page["suivant"]) is None:
                break
        assert vus == ids[:0:-1]
        assert [x["id"] for x in hotel.menage.get("signalements?resolu=true")["elements"]] == ids[:1]
        assert len(hotel.menage.get("signalements")["elements"]) == 5
        assert hotel.menage.get(f"signalements?chambre_id={hotel.chambre_2}")["elements"] == []

    def test_photos(self, hotel: Etablissement, voisin: Etablissement) -> None:
        signalement = self.signaler(hotel.menage)
        chemin = f"signalements/{signalement['id']}/photos"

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
        assert len(hotel.menage.get(f"signalements/{signalement['id']}")["photos"]) == 2
        assert [x["details"].get("photo") for x in hotel.admin.historique()] == [None, True, True]

        assert envoyer(b"pas une image", attendu=422)["code"] == "photo_invalide"
        assert envoyer(b"0" * (10 * 1024 * 1024 + 1), attendu=413)["code"] == "photo_trop_lourde"
        assert len(list(lire_reglages().MEDIA_DIR.rglob("*.webp"))) == 2, "aucun fichier orphelin"

        voisin.admin.get(photo["url"].removeprefix(PREFIXE), attendu=404)
        voisin.admin.get(f"photos/{photo['id']}", attendu=404)


class TestHistorique:
    def test_curseur_et_pages(self, hotel: Etablissement, voisin: Etablissement) -> None:
        voisin.admin.preparer(voisin.chambre, type="depart")
        hotel.reception.preparer(hotel.chambre, type="depart")
        for parti in (True, False):
            hotel.menage.preparer(hotel.chambre, parti=parti)
        hotel.reception.preparer(hotel.chambre_2, type="recouche")

        page = hotel.admin.get("historique?limite=3")
        assert len(page["elements"]) == 3 and page["curseur"] == page["elements"][-1]["id"]
        reste = hotel.admin.get("historique", params={"apres": page["curseur"]})
        assert [x["chambre_id"] for x in reste["elements"]] == [hotel.chambre_2]

        # Filtré, le curseur avance quand même au-delà de ce qui a été écarté.
        filtre = hotel.admin.get("historique?action=signalement.cree&action=signalement.resolu")
        assert filtre["elements"] == [] and filtre["curseur"] == reste["curseur"]
        assert hotel.admin.get(f"programmes/{JOUR}")["curseur"] == reste["curseur"]

        recent = hotel.menage.get(f"chambres/{hotel.chambre}/historique?limite=2")
        ancien = hotel.menage.get(f"chambres/{hotel.chambre}/historique", params={"avant": recent["suivant"]})
        assert [x["details"]["champs"] for x in recent["elements"]] == [{"parti": False}, {"parti": True}]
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
        """Le flux relit l'historique par à-coups ; entre deux lectures, il ne doit garder aucune connexion."""
        limite = time.monotonic() + 3
        while moteur().pool.checkedout():
            assert time.monotonic() < limite, "un flux ouvert garde une connexion à la base"
            time.sleep(0.01)

    @staticmethod
    def lire(serveur: str, qui: Appelant, nombre: int, action=None, **options) -> list[dict]:
        entetes = {"Authorization": f"Bearer {qui.jeton}"} | options.pop("headers", {})
        adresse = f"{serveur}/hotels/{qui.hotel_id}/historique/flux"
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
        hotel.reception.preparer(hotel.chambre, type="depart")

        def action() -> None:
            voisin.reception.preparer(voisin.chambre, type="depart")
            hotel.menage.commencer(hotel.chambre)

        debut = time.monotonic()
        (direct,) = self.lire(serveur, hotel.gouvernante, 1, action)
        assert time.monotonic() - debut < historique.RELECTURE_S / 3, "le signal doit arriver, pas la relecture"
        assert direct["action"] == "menage.commence", "ni le passé, ni l'hôtel voisin"

        tous = self.lire(serveur, hotel.gouvernante, 2, params={"apres": 0})
        assert [x["action"] for x in tous] == ["fiche.creee", "menage.commence"]
        reprise = {"Last-Event-ID": str(tous[0]["id"])}
        assert self.lire(serveur, hotel.gouvernante, 1, params={"apres": 0}, headers=reprise) == [tous[1]]

    def test_acces(self, hotel: Etablissement, serveur: str) -> None:
        assert httpx.get(f"{serveur}/hotels/{hotel.id}/historique/flux").status_code == 401
