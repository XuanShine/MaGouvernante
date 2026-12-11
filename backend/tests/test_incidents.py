from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session, select

from ma_gouvernante.models import Chambre, EvenementSortant, RoleHotel, StatutMenage
from tests.conftest import auth_headers, creer_hotel_et_structure, creer_utilisateur_membre


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (64, 64), color=(20, 120, 180))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_incident_bloquant_photo_et_resolution(client: TestClient, session: Session) -> None:
    hotel_a, _etage_a, ch_a = creer_hotel_et_structure(session, nom="Hôtel A", slug="hotel-a")
    hotel_b, _etage_b, _ch_b = creer_hotel_et_structure(session, nom="Hôtel B", slug="hotel-b")
    assert hotel_a.id and hotel_b.id and ch_a.id

    creer_utilisateur_membre(
        session, identifiant="fm_a", nom="Marie", password="secret", hotel_id=hotel_a.id, role=RoleHotel.femme_de_menage
    )
    creer_utilisateur_membre(
        session, identifiant="maint_a", nom="Luc", password="secret", hotel_id=hotel_a.id, role=RoleHotel.maintenance
    )
    creer_utilisateur_membre(
        session, identifiant="admin_b", nom="Bob", password="secret", hotel_id=hotel_b.id, role=RoleHotel.admin
    )

    h_fm = auth_headers(client, "fm_a", "secret")
    h_maint = auth_headers(client, "maint_a", "secret")
    h_b = auth_headers(client, "admin_b", "secret")

    r_inc = client.post(
        "/api/incidents",
        json={
            "chambre_id": ch_a.id,
            "categorie": "plomberie",
            "gravite": "bloquant",
            "titre": "Fuite importante sous lavabo",
            "description": "Robinet d'arrêt fermé",
            "bloquer_chambre": True,
        },
        headers=h_fm,
    )
    assert r_inc.status_code == 201
    inc_id = r_inc.json()["id"]

    session.expire_all()
    ch_db = session.get(Chambre, ch_a.id)
    assert ch_db is not None
    assert ch_db.hors_service is True
    assert ch_db.statut_courant == StatutMenage.hors_service

    # Upload photo PNG -> convertie en WebP et protégée par hotel_id
    r_photo = client.post(
        f"/api/incidents/{inc_id}/photos",
        files={"file": ("fuite.png", _make_png_bytes(), "image/png")},
        headers=h_fm,
    )
    assert r_photo.status_code == 201
    photo_url = r_photo.json()["url"]

    r_get_ok = client.get(photo_url, headers=h_maint)
    assert r_get_ok.status_code == 200
    assert r_get_ok.headers["content-type"] == "image/webp"

    # Autre hôtel interdit sur la photo
    assert client.get(photo_url, headers=h_b).status_code == 404

    # Résolution par la maintenance -> débloque la chambre en a_faire
    r_res = client.patch(
        f"/api/incidents/{inc_id}",
        json={"statut": "resolu", "commentaire_resolution": "Joint remplacé", "debloquer_chambre": True},
        headers=h_maint,
    )
    assert r_res.status_code == 200
    assert r_res.json()["statut"] == "resolu"

    session.expire_all()
    ch_db2 = session.get(Chambre, ch_a.id)
    assert ch_db2 is not None
    assert ch_db2.hors_service is False
    assert ch_db2.statut_courant == StatutMenage.a_faire

    evts = session.exec(select(EvenementSortant).where(EvenementSortant.chambre_id == ch_a.id)).all()
    types = [e.type_evenement for e in evts]
    assert "incident_bloquant_cree" in types
    assert "incident_bloquant_resolu" in types
