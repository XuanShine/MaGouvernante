"""Connexion, droits, cloisonnement entre hôtels."""

import re

import pytest
from conftest import JOUR, MOT_DE_PASSE, Appelant, Etablissement, connecter
from fastapi.testclient import TestClient

from ma_gouvernante.__main__ import super_admin
from ma_gouvernante.main import PREFIXE


def test_cookie_de_navigateur(client: TestClient, hotel: Etablissement) -> None:
    reponse = client.post("/sessions", json={"identifiant": " Admin_AZUR ", "mot_de_passe": MOT_DE_PASSE})
    assert reponse.status_code == 201
    assert reponse.json()["jeton"] is None, "le jeton ne doit pas être lisible par la page"
    assert "HttpOnly" in reponse.headers["set-cookie"]
    assert client.get("/moi").json()["identifiant"] == "admin_azur"

    assert client.delete("/sessions/courante").status_code == 204
    assert client.get("/moi").status_code == 401


def test_erreurs_au_format_probleme(client: TestClient, hotel: Etablissement) -> None:
    for reponse, statut, code in [
        (client.get("/moi"), 401, "non_authentifie"),
        (client.get("/nulle-part"), 404, "introuvable"),
        (client.post("/sessions", json={"identifiant": "x"}), 422, "requete_invalide"),
        (client.post("/sessions", json={"identifiant": "x", "mot_de_passe": "y"}), 401, "identifiants_invalides"),
        (client.put("/sante"), 405, "requete_invalide"),
    ]:
        assert reponse.headers["content-type"] == "application/problem+json"
        assert (reponse.status_code, reponse.json()["status"], reponse.json()["code"]) == (statut, statut, code)

    invalide = hotel.admin.post("etages", {"numero": 900, "libele": "x"}, attendu=422)
    assert {e["champ"]: e["message"] for e in invalide["erreurs"]} == {
        "numero": "Doit être au plus 200",
        "libelle": "Champ obligatoire",
        "libele": "Champ inconnu",
    }


def test_valeurs_impossibles_a_enregistrer(hotel: Etablissement) -> None:
    admin = hotel.admin
    assert admin.get(f"chambres/{10**30}", attendu=422)["code"] == "requete_invalide"
    chambre = {"etage_id": admin.get("etages")[0]["id"], "nom": "900"}
    admin.post("chambres", chambre | {"ordre": 10**30}, attendu=422)
    for jour in ("0", "1767225600", "20260310", "2026-02-30"):
        assert "AAAA-MM-JJ" in admin.get(f"programmes/{jour}", attendu=422)["detail"]


def test_frein_apres_trop_d_echecs(client: TestClient, hotel: Etablissement) -> None:
    faux = {"identifiant": "admin_azur", "mot_de_passe": "raté"}
    assert [client.post("/sessions", json=faux).status_code for _ in range(9)] == [401] * 8 + [429]
    bon = client.post("/sessions", json=faux | {"mot_de_passe": MOT_DE_PASSE})
    assert bon.status_code == 429 and int(bon.headers["retry-after"]) > 0
    # Les collègues ne sont pas gênés.
    connecter(client, "gouvernante_azur")


def test_toutes_les_adresses_d_un_hotel_sont_fermees_aux_autres(
    client: TestClient, hotel: Etablissement, voisin: Etablissement, racine: Appelant
) -> None:
    """Chaque adresse du contrat : une route ajoutée plus tard est vérifiée sans toucher à ce test."""
    cle = voisin.admin.post("cles-api", {"nom": "PMS", "roles": ["admin"]}, attendu=201)["secret"]
    valeurs = {"hotel_id": hotel.id, "jour": JOUR, "chambre_id": hotel.chambre}
    adresses = [
        (methode.upper(), re.sub(r"{(\w+)}", lambda x: str(valeurs.get(x[1], 1)), chemin))
        for chemin, operations in client.get("/openapi.json").json()["paths"].items()
        if chemin.startswith("/hotels/{hotel_id}")
        for methode in operations.keys() & {"get", "post", "put", "patch", "delete"}
    ]
    assert len(adresses) > 30
    for qui in (voisin.admin, racine, Appelant(client, cle, hotel.id)):
        for methode, adresse in adresses:
            if qui is racine and (methode, adresse) == ("PATCH", f"/hotels/{hotel.id}"):
                continue  # Activer ou désactiver : voir `test_super_admin`.
            if qui.jeton == cle and adresse.endswith("/pointages"):
                continue  # Une clé ne pointe nulle part, même chez elle.
            options = {"json": {}} if methode in ("POST", "PUT", "PATCH") else {}
            assert qui.appeler(methode, adresse, attendu=404, **options)["detail"] == "Hôtel introuvable"


def test_un_hotel_voisin_est_introuvable(hotel: Etablissement, voisin: Etablissement) -> None:
    # Même en passant par son propre hôtel, impossible d'atteindre un objet d'un autre.
    hotel.admin.preparer(hotel.chambre, type="depart")
    signalement = hotel.admin.post("signalements", {"chambre_id": hotel.chambre, "note": "Fuite"})
    for chemin in (
        f"chambres/{hotel.chambre}",
        f"chambres/{hotel.chambre}/historique",
        f"programmes/{JOUR}/fiches/{hotel.chambre}",
        f"signalements/{signalement['id']}",
    ):
        voisin.admin.get(chemin, attendu=404)
    voisin.admin.preparer(hotel.chambre, type="depart", attendu=404)
    voisin.admin.commencer(hotel.chambre, attendu=404)
    voisin.admin.verifier(hotel.chambre, True, attendu=404)
    voisin.admin.post("signalements", {"chambre_id": hotel.chambre, "note": "x"}, attendu=404)
    voisin.admin.patch(f"signalements/{signalement['id']}", {"resolu": True}, attendu=404)
    corps = {"chambre_ids": [hotel.chambre]}
    voisin.admin.post(f"programmes/{JOUR}/affectations", corps, attendu=404)
    assert voisin.admin.get("signalements")["elements"] == []
    assert voisin.admin.get(f"programmes/{JOUR}")["signalements"] == []


def test_permissions_par_role(hotel: Etablissement) -> None:
    def permises(qui: Appelant) -> list[str]:
        (acces,) = qui.get("/moi")["hotels"]
        return acces["permissions"]

    assert permises(hotel.menage) == ["fiches.cocher", "menages.faire"]
    assert permises(hotel.reception) == ["fiches.cocher", "fiches.gerer", "structure.gerer"]
    assert permises(hotel.maintenance) == ["signalements.resoudre"]
    assert set(permises(hotel.admin)) - set(permises(hotel.gouvernante)) == {"roles.configurer", "cles_api.gerer"}

    hotel.menage.patch("", {"nom": "x"}, attendu=403)
    hotel.menage.get("membres", attendu=403)
    hotel.reception.get("membres", attendu=403)
    hotel.menage.put("chambres", {"chambres": []}, attendu=403)
    hotel.menage.patch(f"chambres/{hotel.chambre}", {"notes": "x"}, attendu=403)
    hotel.maintenance.post("etages", {"numero": 3, "libelle": "3"}, attendu=403)
    hotel.gouvernante.get("cles-api", attendu=403)
    hotel.admin.patch("", {"actif": False}, attendu=403)
    hotel.admin.post("/hotels", {"nom": "Autre", "slug": "autre"}, attendu=403)


def test_droits_reglables(hotel: Etablissement) -> None:
    def permises(qui: Appelant) -> set[str]:
        return set(qui.get("/moi")["hotels"][0]["permissions"])

    recu = hotel.reception.get("")
    assert recu["roles_preparation"] == recu["roles_chambres"] == ["admin", "gouvernante", "receptionniste"]
    assert recu["roles_affectation"] == ["admin", "gouvernante"]
    pms = Appelant(
        hotel.admin.client,
        hotel.admin.post("cles-api", {"nom": "PMS", "roles": ["receptionniste"]}, attendu=201)["secret"],
        hotel.id,
    )

    # Préparer
    assert hotel.reception.preparer(hotel.chambre, type="depart")["type"] == "depart"
    hotel.maintenance.preparer(hotel.chambre, type="recouche", attendu=403)
    rendu = hotel.admin.patch("", {"roles_preparation": ["maintenance", "admin", "maintenance"]})
    assert rendu["roles_preparation"] == ["admin", "maintenance"]
    assert permises(hotel.maintenance) == {"fiches.cocher", "fiches.gerer", "signalements.resoudre"}
    assert hotel.maintenance.preparer(hotel.chambre, type="recouche", parti=True)["parti"] is True
    for qui in (hotel.reception, hotel.gouvernante, pms):
        qui.preparer(hotel.chambre, type="depart", attendu=403)
        assert qui.preparer(hotel.chambre, parti=False)["parti"] is False, "dire qu'un client est parti reste permis"

    # Affecter
    lina = {"affecte_ids": [hotel.ids["femme_de_menage"]]}
    hotel.reception.preparer(hotel.chambre, **lina, attendu=403)
    hotel.admin.patch("", {"roles_affectation": ["receptionniste"]})
    assert len(hotel.reception.preparer(hotel.chambre, **lina)["affectes"]) == 1
    lot = {"chambre_ids": [hotel.chambre], "ajouter": [], "retirer": lina["affecte_ids"]}
    hotel.admin.post(f"programmes/{JOUR}/affectations", lot, attendu=403)
    assert hotel.reception.post(f"programmes/{JOUR}/affectations", lot)[0]["affectes"] == []

    # Modifier les chambres
    for qui in (hotel.reception, pms):
        assert qui.patch(f"chambres/{hotel.chambre}", {"notes": "x"})["notes"] == "x"
    hotel.admin.patch("", {"roles_chambres": []})
    for qui in (hotel.admin, hotel.gouvernante, hotel.reception, pms):
        qui.patch(f"chambres/{hotel.chambre}", {"notes": "y"}, attendu=403)

    # Personne ne peut se rendre un droit, et la direction garde toujours la main.
    for champ in ("roles_preparation", "roles_affectation", "roles_chambres"):
        hotel.gouvernante.patch("", {champ: ["gouvernante"]}, attendu=403)
        for faux in (None, ["pdg"], "admin"):
            hotel.admin.patch("", {champ: faux}, attendu=422)
    hotel.admin.patch("", {"roles_chambres": ["admin"]})
    hotel.admin.patch(f"chambres/{hotel.chambre}", {"notes": "y"})


def test_super_admin(racine: Appelant, hotel: Etablissement) -> None:
    neuf = racine.post("/hotels", {"nom": "Neuf", "slug": "neuf"}, attendu=201)
    assert racine.post("/hotels", {"nom": "Neuf", "slug": "neuf"}, attendu=409)["code"] == "doublon"
    racine.post("/hotels", {"nom": "X", "slug": "xx", "fuseau_horaire": "Lune/Mer"}, attendu=422)
    assert racine.get("/moi")["hotels"] == [], "il gère la liste des hôtels, il n'entre dans aucun"

    racine.patch("", {"actif": False})
    hotel.admin.get("", attendu=404)
    assert hotel.admin.get("/moi")["hotels"] == []
    assert [h["actif"] for h in racine.get("/hotels")] == [False, True]
    racine.patch("", {"actif": True})
    hotel.admin.get("")

    for reglage in ({"nom": "x"}, {"actif": False, "nom": "x"}, {"roles_chambres": ["admin"]}):
        racine.patch("", reglage, attendu=403)
    assert hotel.admin.get("")["actif"] is True
    racine.patch(f"/hotels/{neuf['id'] + 1}", {"actif": False}, attendu=404)


class TestAdministrateurs:
    CLAIRE = {"identifiant": "Claire", "nom": "Claire", "mot_de_passe": "claire-1234"}

    def test_du_super_admin_a_l_equipe(self, client: TestClient, racine: Appelant) -> None:
        """Le super-admin crée l'hôtel et son administratrice ; elle crée ses utilisateurs et leur donne un rôle."""
        neuf = racine.post("/hotels", {"nom": "Neuf", "slug": "neuf"})
        claire = racine.post("/administrateurs", self.CLAIRE, attendu=201)
        assert (claire["identifiant"], claire["hotel_ids"]) == ("claire", [])
        session = connecter(client, "claire", neuf["id"], "claire-1234")
        session.get("", attendu=404)

        adresse = f"/administrateurs/{claire['utilisateur_id']}"
        assert racine.patch(adresse, {"hotel_ids": [neuf["id"]]})["hotel_ids"] == [neuf["id"]]
        (acces,) = session.get("/moi")["hotels"]
        assert (acces["hotel"]["nom"], acces["role"]) == ("Neuf", "admin")
        lina = {"identifiant": "lina", "nom": "Lina", "mot_de_passe": "lina-1234", "role": "femme_de_menage"}
        membre = session.post("membres", lina, attendu=201)
        assert session.patch(f"membres/{membre['id']}", {"role": "gouvernante"})["role"] == "gouvernante"

        # Le super-admin ne voit que les administrateurs, pas les équipes.
        assert "lina" not in {x["identifiant"] for x in racine.get("/administrateurs")}
        racine.patch(f"/administrateurs/{membre['utilisateur_id']}", {"hotel_ids": []}, attendu=404)

    def test_changer_d_hotel(self, client, racine: Appelant, hotel: Etablissement, voisin: Etablissement) -> None:
        claire = racine.post("/administrateurs", self.CLAIRE | {"hotel_ids": [hotel.id, voisin.id]}, attendu=201)
        adresse = f"/administrateurs/{claire['utilisateur_id']}"
        session = connecter(client, "claire", hotel.id, "claire-1234")
        assert len(session.get("/moi")["hotels"]) == 2

        # Un hôtel ne peut pas prendre le compte de quelqu'un qui en administre un autre.
        membre = next(x for x in hotel.admin.get("membres") if x["identifiant"] == "claire")
        assert membre["compte_modifiable"] is False
        for vol in ({"mot_de_passe": "pirate-1234"}, {"email": "pirate@test"}, {"nom": "Pirate"}):
            refus = hotel.admin.patch(f"membres/{membre['id']}", vol, attendu=403)
            assert refus["code"] == "compte_partage"

        racine.patch(adresse, {"hotel_ids": [voisin.id]})
        session.get("", attendu=404)
        assert "claire" not in {x["identifiant"] for x in hotel.admin.get("membres")}
        voisin.admin.get("membres")

        racine.patch(adresse, {"hotel_ids": [10**6]}, attendu=422)
        rendu = racine.patch(adresse, {"nom": "Claire D.", "mot_de_passe": "nouveau-mdp"})
        assert (rendu["nom"], rendu["hotel_ids"]) == ("Claire D.", [voisin.id])
        session.get("/moi", attendu=401)
        connecter(client, "claire", voisin.id, "nouveau-mdp").get("")

    def test_reserve_au_super_admin(self, racine: Appelant, hotel: Etablissement, pms: Appelant) -> None:
        claire = racine.post("/administrateurs", self.CLAIRE)
        for qui in (hotel.admin, hotel.gouvernante, pms):
            qui.get("/administrateurs", attendu=403)
            qui.post("/administrateurs", self.CLAIRE | {"identifiant": "autre"}, attendu=403)
            qui.patch(f"/administrateurs/{claire['utilisateur_id']}", {"hotel_ids": [hotel.id]}, attendu=403)
        assert racine.post("/administrateurs", self.CLAIRE, attendu=409)["code"] == "doublon"

        # Ni un autre super-administrateur, ni un membre d'une équipe.
        racine_id = racine.get("/moi")["utilisateur_id"]
        for autre in (racine_id, hotel.ids["gouvernante"]):
            racine.patch(f"/administrateurs/{autre}", {"mot_de_passe": "12345678"}, attendu=404)

    def test_commande_super_admin(self, monkeypatch, client: TestClient, hotel: Etablissement) -> None:
        monkeypatch.setattr("builtins.input", lambda: MOT_DE_PASSE)
        with pytest.raises(SystemExit, match="travaille dans un hôtel"):
            super_admin("admin_azur", "x")
        super_admin("chef", "Chef")
        assert connecter(client, "chef").get("/moi")["super_admin"] is True


def test_heure_de_planification(hotel: Etablissement) -> None:
    assert hotel.reception.get("")["heure_planification"] == "18:00"
    assert hotel.gouvernante.patch("", {"heure_planification": "15:30"})["heure_planification"] == "15:30"
    (acces,) = hotel.reception.get("/moi")["hotels"]
    assert acces["hotel"]["heure_planification"] == "15:30"
    for refusee in ("24:00", "9:00", "", None):
        hotel.admin.patch("", {"heure_planification": refusee}, attendu=422)
    hotel.reception.patch("", {"heure_planification": "12:00"}, attendu=403)


class TestEquipe:
    def test_cycle_de_vie(self, client: TestClient, hotel: Etablissement) -> None:
        incomplet = {"identifiant": "Lina", "role": "femme_de_menage"}
        hotel.gouvernante.post("membres", incomplet, attendu=422)
        lina = hotel.gouvernante.post("membres", incomplet | {"nom": "Lina", "mot_de_passe": "lina-1234"}, attendu=201)
        assert lina["identifiant"] == "lina"
        session = connecter(client, "LINA", hotel.id, "lina-1234")

        hotel.gouvernante.patch(f"membres/{lina['id']}", {"mot_de_passe": "nouveau-mdp"})
        session.get("/moi", attendu=401)
        session = connecter(client, "lina", hotel.id, "nouveau-mdp")

        hotel.gouvernante.delete(f"membres/{lina['id']}/sessions", attendu=204)
        session.get("/moi", attendu=401)

        session = connecter(client, "lina", hotel.id, "nouveau-mdp")
        hotel.gouvernante.patch(f"membres/{lina['id']}", {"actif": False})
        session.get("", attendu=404)

    @pytest.mark.parametrize("cible", ["racine", "admin_voisin", "femme_de_menage_voisin"])
    def test_impossible_de_faire_venir_quelqu_un_d_ailleurs(
        self, client: TestClient, hotel: Etablissement, voisin: Etablissement, racine: Appelant, cible: str
    ) -> None:
        """Auparavant, l'identifiant suffisait pour voir le nom et l'e-mail d'une personne d'un autre hôtel."""
        corps = {"identifiant": cible.upper(), "role": "femme_de_menage"}
        hotel.admin.post("membres", corps, attendu=422)
        refus = hotel.admin.post("membres", corps | {"nom": "Z", "mot_de_passe": "12345678"}, attendu=409)
        assert (refus["code"], refus["detail"]) == (
            "doublon",
            f"L'identifiant « {cible} » est déjà pris. Choisissez-en un autre",
        )
        assert len(hotel.admin.get("membres")) == 5
        connecter(client, cible)

    def test_les_admins_sont_proteges(self, hotel: Etablissement) -> None:
        admin = next(x for x in hotel.admin.get("membres") if x["role"] == "admin")
        hotel.gouvernante.patch(f"membres/{admin['id']}", {"nom": "x"}, attendu=403)
        hotel.gouvernante.delete(f"membres/{admin['id']}/sessions", attendu=403)
        nouveau = {"identifiant": "chef", "nom": "Chef", "mot_de_passe": "12345678", "role": "admin"}
        hotel.gouvernante.post("membres", nouveau, attendu=403)
        for perte in ({"role": "gouvernante"}, {"actif": False}):
            refus = hotel.admin.patch(f"membres/{admin['id']}", perte, attendu=409)
            assert refus["code"] == "dernier_admin"


def test_mon_compte(client: TestClient, hotel: Etablissement) -> None:
    autre_appareil = connecter(client, "admin_azur", hotel.id)
    assert sorted(x["courante"] for x in hotel.admin.get("/sessions")) == [False, True]
    assert hotel.admin.patch("/moi", {"nom": "Claire", "email": ""})["email"] is None

    changement = {"actuel": "faux", "nouveau": "encore-mieux"}
    assert hotel.admin.put("/moi/mot-de-passe", changement, attendu=403)["code"] == "mot_de_passe_incorrect"
    hotel.admin.put("/moi/mot-de-passe", changement | {"actuel": MOT_DE_PASSE}, attendu=204)
    autre_appareil.get("/moi", attendu=401)
    hotel.admin.get("/moi")

    # Fermer la session de quelqu'un d'autre est impossible.
    (session,) = hotel.menage.get("/sessions")
    hotel.admin.delete(f"/sessions/{session['id']}", attendu=404)


def test_cle_api(hotel: Etablissement, voisin: Etablissement, pms: Appelant) -> None:
    moi = pms.get("/moi")
    assert (moi["nature"], moi["nom"], moi["hotels"][0]["role"]) == ("cle_api", "MaRéceptionniste", None)
    Appelant(pms.client, pms.jeton, voisin.id).get("", attendu=404)
    pms.get("/sessions", attendu=403)
    pms.get("membres", attendu=403)

    (cle,) = hotel.admin.get("cles-api")
    assert pms.jeton.startswith(cle["prefixe"]) and cle["derniere_utilisation_le"]
    hotel.admin.delete(f"cles-api/{cle['id']}", attendu=204)
    pms.get("/moi", attendu=401)
    hotel.admin.delete(f"cles-api/{cle['id']}", attendu=404)


def test_roles_d_une_cle(hotel: Etablissement) -> None:
    def creer(*roles: str, attendu: int = 201) -> Appelant:
        cree = hotel.admin.post("cles-api", {"nom": "Logiciel", "roles": list(roles)}, attendu=attendu)
        return Appelant(hotel.admin.client, cree.get("secret"), hotel.id)

    def droits(qui: Appelant) -> set[str]:
        (acces,) = qui.get("/moi")["hotels"]
        assert not acces["pointage_requis"]
        return set(acces["permissions"])

    for role, personne in (
        ("admin", hotel.admin),
        ("gouvernante", hotel.gouvernante),
        ("receptionniste", hotel.reception),
        ("femme_de_menage", hotel.menage),
        ("maintenance", hotel.maintenance),
    ):
        assert droits(creer(role)) == droits(personne), role
    assert droits(creer("femme_de_menage", "maintenance")) == droits(hotel.menage) | droits(hotel.maintenance)

    creer("maintenance", "admin", "maintenance")
    assert hotel.admin.get("cles-api")[0]["roles"] == ["admin", "maintenance"]
    for refuses in ([], ["pms"]):
        creer(*refuses, attendu=422)
    hotel.admin.post("cles-api", {"nom": "Sans rôle"}, attendu=422)


def test_une_cle_travaille_selon_ses_roles(hotel: Etablissement) -> None:
    def creer(*roles: str) -> Appelant:
        cree = hotel.admin.post("cles-api", {"nom": "Tablette", "roles": list(roles)}, attendu=201)
        return Appelant(hotel.admin.client, cree["secret"], hotel.id)

    hotel.admin.patch("", {"roles_pointage": ["femme_de_menage", "gouvernante"]})
    menage, verif = creer("femme_de_menage"), creer("gouvernante")
    hotel.admin.preparer(hotel.chambre, type="depart")
    assert menage.commencer(hotel.chambre)["statut"] == "en_cours", "une clé ne pointe pas"
    fiche = menage.finir(hotel.chambre)
    assert (fiche["statut"], fiche["menages"][0]["auteur"]) == ("faite", None)
    menage.verifier(hotel.chambre, True, attendu=403)
    assert verif.verifier(hotel.chambre, True)["fiche"]["statut"] == "verifiee"
    auteur = hotel.admin.historique()[-1]["auteur"]
    assert (auteur["nature"], auteur["nom"]) == ("cle_api", "Tablette")

    # Seule la direction, personne ou logiciel, touche à la direction.
    patron = next(x for x in hotel.admin.get("membres") if x["role"] == "admin")
    verif.patch(f"membres/{patron['id']}", {"nom": "x"}, attendu=403)
    verif.get("cles-api", attendu=403)
    assert creer("maintenance", "admin").patch(f"membres/{patron['id']}", {"nom": "Alex"})["nom"] == "Alex"


def test_documentation_publiee(client: TestClient) -> None:
    contrat = client.get("/openapi.json").json()
    assert contrat["info"]["title"] == "MaGouvernante" and "Rejouer sans risque" in contrat["info"]["description"]
    assert f"{PREFIXE}/openapi.json" in client.get("/docs").text
