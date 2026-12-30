from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from conftest import JOUR, Appelant, Etablissement
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante.db import nouvelle_session

PROGRAMME = f"programmes/{JOUR}"


@pytest.fixture
def pointeuse(hotel: Etablissement) -> Etablissement:
    """Un hôtel où la gouvernante et le ménage pointent, comme au départ."""
    hotel.admin.patch("", {"roles_pointage": ["femme_de_menage", "gouvernante"]})
    return hotel


def pointer(qui: Appelant, type_: str, **o) -> dict:
    return qui.post("pointages", {"type": type_}, **o)


def acces(qui: Appelant) -> dict:
    (acces,) = qui.get("/moi")["hotels"]
    return acces


def refuse(qui: Appelant, chemin: str = PROGRAMME) -> bool:
    return (
        qui.client.get(f"/hotels/{qui.hotel_id}/{chemin}", headers={"Authorization": f"Bearer {qui.jeton}"}).status_code
        == 403
    )


def reculer(jours: int = 0, heures: int = 0) -> None:
    """Vieillit tous les pointages : l'heure du serveur ne se choisit pas."""
    with nouvelle_session() as db:
        for pointage in db.exec(select(m.Pointage)):
            pointage.instant -= timedelta(days=jours, hours=heures)
        db.commit()


def test_acces_seulement_entre_arrivee_et_depart(pointeuse: Etablissement) -> None:
    marie = pointeuse.menage
    assert marie.get(PROGRAMME, attendu=403)["code"] == "pointage_requis"
    assert (acces(marie)["pointage_requis"], acces(marie)["dernier_pointage"]) == (True, None)

    arrivee = pointer(marie, "in", attendu=201)
    assert arrivee["type"] == "in"
    assert arrivee["auteur"]["utilisateur_id"] == pointeuse.ids["femme_de_menage"]
    assert acces(marie)["dernier_pointage"] == arrivee
    marie.get(PROGRAMME)

    pointer(marie, "out")
    assert marie.get(PROGRAMME, attendu=403)["code"] == "pointage_requis"
    pointer(marie, "in")
    marie.get(PROGRAMME)


def test_rien_ne_passe_sans_pointer(pointeuse: Etablissement) -> None:
    """Lectures, gestes, réglages et direct : tout l'hôtel est fermé."""
    pointeuse.admin.preparer(pointeuse.chambre, type="depart")
    marie, nadia = pointeuse.menage, pointeuse.gouvernante
    for chemin in ("", "historique", "historique/flux", "signalements", "chambres", "etages"):
        assert marie.get(chemin, attendu=403)["code"] == "pointage_requis", chemin
    for reponse in (
        marie.commencer(pointeuse.chambre, attendu=403),
        marie.preparer(pointeuse.chambre, parti=True, attendu=403),
        marie.post("signalements", {"note": "x"}, attendu=403),
        nadia.verifier(pointeuse.chambre, True, attendu=403),
        nadia.get("membres", attendu=403),
    ):
        assert reponse["code"] == "pointage_requis"
    # Le compte et la déconnexion restent accessibles.
    marie.get("/sessions")
    marie.delete("/sessions/courante", attendu=204)


def test_arrivee_d_hier_ne_compte_plus(pointeuse: Etablissement) -> None:
    marie = pointeuse.menage
    pointer(marie, "in")
    reculer(jours=1)
    assert acces(marie)["dernier_pointage"]["type"] == "in"
    assert refuse(marie)
    pointer(marie, "in")
    assert not refuse(marie)
    with nouvelle_session() as db:
        assert len(db.exec(select(m.Pointage)).all()) == 2


def test_le_jour_est_celui_de_l_hotel(pointeuse: Etablissement) -> None:
    """Le même instant est aujourd'hui dans un fuseau et hier dans un autre."""
    pointer(pointeuse.menage, "in")
    maintenant = datetime.now(ZoneInfo("UTC"))
    # Un fuseau où il est entre midi et 13 h : reculer de 14 h y change de jour, pas reculer de 10 h.
    ici = (12 - maintenant.hour) % 24
    ici = ici - 24 if ici > 14 else ici
    # Etc/GMT inverse le signe : Etc/GMT-3 est en avance de 3 h.
    pointeuse.admin.patch("", {"fuseau_horaire": f"Etc/GMT{-ici:+d}" if ici else "Etc/GMT"})
    reculer(heures=10)
    assert not refuse(pointeuse.menage)
    reculer(heures=4)
    assert refuse(pointeuse.menage)


def test_pointer_deux_fois_ne_change_rien(pointeuse: Etablissement) -> None:
    marie = pointeuse.menage
    for type_ in ("in", "out"):
        assert pointer(marie, type_) == pointer(marie, type_)
    with nouvelle_session() as db:
        assert [p.type for p in db.exec(select(m.Pointage).order_by(m.Pointage.id))] == ["in", "out"]
    pointer(marie, "pause", attendu=422)


def test_chacun_pointe_pour_soi_et_par_hotel(pointeuse: Etablissement, voisin: Etablissement, racine: Appelant) -> None:
    pointer(pointeuse.menage, "in")
    assert refuse(pointeuse.gouvernante)

    # Un administrateur de deux hôtels pointe dans chacun.
    admin = pointeuse.admin
    racine.patch(f"/administrateurs/{pointeuse.ids['admin']}", {"hotel_ids": [pointeuse.id, voisin.id]})
    for etablissement in (pointeuse, voisin):
        etablissement.admin.patch("", {"roles_pointage": ["admin", "femme_de_menage"]})
    pointer(admin, "in")
    assert not refuse(admin)
    assert refuse(Appelant(admin.client, admin.jeton, voisin.id))
    pointer(voisin.menage, "in", attendu=201)
    voisin.menage.hotel_id = pointeuse.id
    pointer(voisin.menage, "in", attendu=404)


def test_qui_ne_pointe_pas(pointeuse: Etablissement, pms: Appelant) -> None:
    for qui in (pointeuse.admin, pointeuse.reception, pointeuse.maintenance, pms):
        qui.get(PROGRAMME)
        assert acces(qui)["pointage_requis"] is False
    pointeuse.admin.patch("", {"roles_pointage": list(m.RoleMembre)})
    assert refuse(pointeuse.admin)
    pms.get(PROGRAMME)
    pointer(pms, "in", attendu=403)


def test_seule_la_direction_choisit_les_roles(pointeuse: Etablissement, racine: Appelant) -> None:
    pointer(pointeuse.gouvernante, "in")
    refus = pointeuse.gouvernante.patch("", {"roles_pointage": []}, attendu=403)
    assert refus["code"] == "acces_refuse"
    pointeuse.gouvernante.patch("", {"nom": "Azur"})
    pointeuse.admin.patch("", {"roles_pointage": ["pdg"]}, attendu=422)
    pointeuse.admin.patch("", {"roles_pointage": None}, attendu=422)

    rendu = pointeuse.admin.patch("", {"roles_pointage": ["maintenance", "gouvernante", "maintenance"]})
    assert rendu["roles_pointage"] == ["gouvernante", "maintenance"]
    pointeuse.menage.get(PROGRAMME)
    assert refuse(pointeuse.maintenance)

    neuf = racine.post("/hotels", {"nom": "Neuf", "slug": "neuf"})
    assert neuf["roles_pointage"] == ["gouvernante", "femme_de_menage"]
