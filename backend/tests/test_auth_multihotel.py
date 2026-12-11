from fastapi.testclient import TestClient
from sqlmodel import Session

from ma_gouvernante.models import RoleHotel, TagNfc
from tests.conftest import auth_headers, creer_hotel_et_structure, creer_utilisateur_membre


def test_login_me_et_revocation_session(client: TestClient, session: Session) -> None:
    hotel_a, _etage_a, _ch_a = creer_hotel_et_structure(session, nom="Hôtel A", slug="hotel-a")
    assert hotel_a.id is not None
    _admin_a, _m_admin = creer_utilisateur_membre(
        session, identifiant="admin_a", nom="Admin A", password="secret", hotel_id=hotel_a.id, role=RoleHotel.admin
    )
    _marie, membre_marie = creer_utilisateur_membre(
        session,
        identifiant="marie_a",
        nom="Marie A",
        password="secret",
        hotel_id=hotel_a.id,
        role=RoleHotel.femme_de_menage,
    )
    assert membre_marie is not None and membre_marie.id is not None

    h_admin = auth_headers(client, "admin_a", "secret")
    h_marie = auth_headers(client, "marie_a", "secret")

    me_resp = client.get("/api/auth/me", headers=h_marie)
    assert me_resp.status_code == 200
    assert me_resp.json()["hotel"]["slug"] == "hotel-a"
    assert me_resp.json()["role"] == "femme_de_menage"

    rev_resp = client.post(f"/api/equipe/{membre_marie.id}/revoquer-sessions", headers=h_admin)
    assert rev_resp.status_code == 200
    assert rev_resp.json()["revoquees"] == 1

    # Après révocation, le token de Marie renvoie 401
    assert client.get("/api/auth/me", headers=h_marie).status_code == 401


def test_isolation_multihotels_stricte(client: TestClient, session: Session) -> None:
    hotel_a, _etage_a, ch_a = creer_hotel_et_structure(session, nom="Hôtel A", slug="hotel-a")
    hotel_b, _etage_b, _ch_b = creer_hotel_et_structure(session, nom="Hôtel B", slug="hotel-b")
    assert hotel_a.id and hotel_b.id and ch_a.id

    _u_a, _ = creer_utilisateur_membre(
        session, identifiant="gouv_a", nom="Gouv A", password="secret", hotel_id=hotel_a.id, role=RoleHotel.gouvernante
    )
    _u_b, _ = creer_utilisateur_membre(
        session, identifiant="gouv_b", nom="Gouv B", password="secret", hotel_id=hotel_b.id, role=RoleHotel.gouvernante
    )

    tag_a = TagNfc(hotel_id=hotel_a.id, chambre_id=ch_a.id, token="tokhotelA123", emplacement="Porte")
    session.add(tag_a)
    session.commit()

    h_b = auth_headers(client, "gouv_b", "secret")

    # Gouv B ne peut ni lire la chambre de A, ni la transitionner, ni modifier sa fiche, ni résoudre son NFC
    assert client.get(f"/api/chambres/{ch_a.id}/detail", headers=h_b).status_code == 404
    assert (
        client.post(
            f"/api/menage/fiches/{ch_a.id}/transition",
            json={"nouveau_statut": "en_cours"},
            headers=h_b,
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/api/menage/fiches/{ch_a.id}",
            json={"categorie": "depart"},
            headers=h_b,
        ).status_code
        == 404
    )
    assert client.get("/api/nfc/resolve/tokhotelA123", headers=h_b).status_code == 404
