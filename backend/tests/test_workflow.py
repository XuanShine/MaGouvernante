from fastapi.testclient import TestClient
from sqlmodel import Session, select

from ma_gouvernante.models import EvenementSortant, HistoriqueAction, RoleHotel, StatutMenage
from tests.conftest import auth_headers, creer_hotel_et_structure, creer_utilisateur_membre


def test_workflow_controle_obligatoire_on(client: TestClient, session: Session) -> None:
    hotel, _etage, chambre = creer_hotel_et_structure(
        session,
        nom="Hôtel Contrôle ON",
        slug="controle-on",
        controle_obligatoire=True,
    )
    assert hotel.id and chambre.id
    creer_utilisateur_membre(
        session, identifiant="fm1", nom="Marie", password="secret", hotel_id=hotel.id, role=RoleHotel.femme_de_menage
    )
    creer_utilisateur_membre(
        session, identifiant="gouv1", nom="Nadia", password="secret", hotel_id=hotel.id, role=RoleHotel.gouvernante
    )

    h_fm = auth_headers(client, "fm1", "secret")
    h_gouv = auth_headers(client, "gouv1", "secret")

    # Femme de ménage : a_faire -> en_cours
    r1 = client.post(
        f"/api/menage/fiches/{chambre.id}/transition",
        json={"nouveau_statut": "en_cours", "via_nfc": True},
        headers=h_fm,
    )
    assert r1.status_code == 200
    assert r1.json()["statut_menage"] == "en_cours"

    # Femme de ménage ne peut PAS passer directement à prete quand controle_obligatoire=True
    r_refus = client.post(
        f"/api/menage/fiches/{chambre.id}/transition",
        json={"nouveau_statut": "prete"},
        headers=h_fm,
    )
    assert r_refus.status_code == 403

    # Femme de ménage : en_cours -> a_controler
    r2 = client.post(
        f"/api/menage/fiches/{chambre.id}/transition",
        json={"nouveau_statut": "a_controler"},
        headers=h_fm,
    )
    assert r2.status_code == 200
    assert r2.json()["statut_menage"] == "a_controler"

    # Gouvernante : a_controler -> prete
    r3 = client.post(
        f"/api/menage/fiches/{chambre.id}/transition",
        json={"nouveau_statut": "prete"},
        headers=h_gouv,
    )
    assert r3.status_code == 200
    assert r3.json()["statut_menage"] == "prete"

    session.expire_all()
    ch_db = session.get(type(chambre), chambre.id)
    assert ch_db is not None
    assert ch_db.statut_courant == StatutMenage.prete

    hist = session.exec(select(HistoriqueAction).where(HistoriqueAction.chambre_id == chambre.id)).all()
    assert len(hist) == 3
    assert hist[0].via_nfc is True

    evts = session.exec(select(EvenementSortant).where(EvenementSortant.chambre_id == chambre.id)).all()
    assert len(evts) == 1
    assert evts[0].payload["etat_pms"] == "pret"

    # Gouvernante demande une reprise : prete -> a_faire => événement non_pret
    r4 = client.post(
        f"/api/menage/fiches/{chambre.id}/transition",
        json={"nouveau_statut": "a_faire", "commentaire": "Miroir à revoir"},
        headers=h_gouv,
    )
    assert r4.status_code == 200
    evts2 = session.exec(
        select(EvenementSortant).where(EvenementSortant.chambre_id == chambre.id).order_by(EvenementSortant.id)
    ).all()
    assert len(evts2) == 2
    assert evts2[1].payload["etat_pms"] == "non_pret"


def test_workflow_controle_obligatoire_off(client: TestClient, session: Session) -> None:
    hotel, _etage, chambre = creer_hotel_et_structure(
        session,
        nom="Hôtel Contrôle OFF",
        slug="controle-off",
        controle_obligatoire=False,
    )
    assert hotel.id and chambre.id
    creer_utilisateur_membre(
        session, identifiant="fm2", nom="Sophie", password="secret", hotel_id=hotel.id, role=RoleHotel.femme_de_menage
    )
    h_fm = auth_headers(client, "fm2", "secret")

    assert (
        client.post(
            f"/api/menage/fiches/{chambre.id}/transition",
            json={"nouveau_statut": "en_cours"},
            headers=h_fm,
        ).status_code
        == 200
    )

    r_prete = client.post(
        f"/api/menage/fiches/{chambre.id}/transition",
        json={"nouveau_statut": "prete"},
        headers=h_fm,
    )
    assert r_prete.status_code == 200
    assert r_prete.json()["statut_menage"] == "prete"
