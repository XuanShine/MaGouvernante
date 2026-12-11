from fastapi.testclient import TestClient
from sqlmodel import Session, select

from ma_gouvernante.models import HistoriqueAction, RoleHotel, TypeAction
from tests.conftest import auth_headers, creer_hotel_et_structure, creer_utilisateur_membre


def test_nfc_lifecycle_et_masquage_nom_client(client: TestClient, session: Session) -> None:
    hotel, _etage, chambre = creer_hotel_et_structure(
        session,
        nom="Hôtel NFC",
        slug="hotel-nfc",
        afficher_nom_client=False,
    )
    assert hotel.id and chambre.id
    creer_utilisateur_membre(
        session, identifiant="gouv", nom="Nadia", password="secret", hotel_id=hotel.id, role=RoleHotel.gouvernante
    )
    creer_utilisateur_membre(
        session, identifiant="fm", nom="Marie", password="secret", hotel_id=hotel.id, role=RoleHotel.femme_de_menage
    )

    h_gouv = auth_headers(client, "gouv", "secret")
    h_fm = auth_headers(client, "fm", "secret")

    # Gouvernante renseigne le nom client dans le programme du jour
    r_prog = client.put(
        f"/api/menage/fiches/{chambre.id}",
        json={"categorie": "enchainement", "nom_client": "M. Dupont", "depart_fait": True},
        headers=h_gouv,
    )
    assert r_prog.status_code == 200
    assert r_prog.json()["nom_client"] == "M. Dupont"

    # Création pastille NFC
    r_tag = client.post(
        f"/api/nfc/chambres/{chambre.id}/tags",
        json={"emplacement": "Encadrement porte"},
        headers=h_gouv,
    )
    assert r_tag.status_code == 201
    tag = r_tag.json()
    token = tag["token"]

    # Non authentifié -> 401
    assert client.get(f"/api/nfc/resolve/{token}").status_code == 401

    # Membre valide -> 200 + HistoriqueAction scan_nfc
    r_res = client.get(f"/api/nfc/resolve/{token}", headers=h_fm)
    assert r_res.status_code == 200
    assert r_res.json()["chambre_id"] == chambre.id

    scans = session.exec(
        select(HistoriqueAction).where(
            HistoriqueAction.chambre_id == chambre.id,
            HistoriqueAction.type_action == TypeAction.scan_nfc,
        )
    ).all()
    assert len(scans) == 1
    assert scans[0].via_nfc is True

    # Détail chambre : nom_client masqué pour femme_de_menage, visible pour gouvernante
    detail_fm = client.get(f"/api/chambres/{chambre.id}/detail", headers=h_fm)
    assert detail_fm.status_code == 200
    assert detail_fm.json()["fiche"]["nom_client"] is None

    detail_gouv = client.get(f"/api/chambres/{chambre.id}/detail", headers=h_gouv)
    assert detail_gouv.status_code == 200
    assert detail_gouv.json()["fiche"]["nom_client"] == "M. Dupont"

    # Révocation pastille -> 404 ensuite
    assert client.delete(f"/api/nfc/tags/{tag['id']}", headers=h_gouv).status_code == 200
    assert client.get(f"/api/nfc/resolve/{token}", headers=h_fm).status_code == 404
