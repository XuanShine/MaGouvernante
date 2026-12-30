"""Le serveur doit offrir exactement ce que décrit `api/openapi.yaml`, ni plus, ni moins.

On compare le contrat au schéma que FastAPI déduit du code, après avoir gommé ce qui n'engage pas
(titres, descriptions) et les différentes façons d'écrire la même chose (`T | null`).
"""

from typing import Any

import pytest
import yaml
from fastapi.openapi.utils import get_openapi

from ma_gouvernante import schemas
from ma_gouvernante.config import Reglages
from ma_gouvernante.main import PREFIXE, creer_api, creer_app

SANS_ENGAGEMENT = {"title", "description", "summary", "example", "examples"}
METHODES = {"get", "post", "put", "patch", "delete"}


def _nom(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def _suivre(document: dict, objet: dict) -> dict:
    if "$ref" not in objet:
        return objet
    cible = document
    for cle in objet["$ref"].removeprefix("#/").split("/"):
        cible = cible[cle]
    return cible


def _forme(schema: Any) -> Any:
    """Forme canonique d'un schéma ; les références restent des noms, comparés à part."""
    if isinstance(schema, list):
        return [_forme(x) for x in schema]
    if not isinstance(schema, dict):
        return schema

    schema = {c: v for c, v in schema.items() if c not in SANS_ENGAGEMENT}
    nul = False
    if "anyOf" in schema:
        branches = schema.pop("anyOf")
        nul = {"type": "null"} in branches
        utiles = [b for b in branches if b != {"type": "null"}]
        if len(utiles) == 1:
            schema |= {c: v for c, v in utiles[0].items() if c not in SANS_ENGAGEMENT}
        else:
            schema["anyOf"] = utiles
    if isinstance(schema.get("type"), list):
        nul = nul or "null" in schema["type"]
        (schema["type"],) = [t for t in schema["type"] if t != "null"]
    if schema.get("default", ...) is None:
        del schema["default"]

    forme: dict[str, Any] = {}
    for cle, valeur in schema.items():
        if cle == "$ref":
            forme["$ref"] = _nom(valeur)
        elif cle == "properties":
            forme[cle] = {nom: _forme(v) for nom, v in valeur.items()}
        elif cle in ("required", "enum"):
            forme[cle] = sorted(valeur)
        else:
            forme[cle] = _forme(valeur)
    if nul:
        forme["nul"] = True
    return forme


def _parametres(document: dict, *listes: list[dict]) -> dict:
    formes = {}
    for parametre in (_suivre(document, p) for liste in listes for p in liste):
        forme = _forme(parametre["schema"])
        # Un paramètre d'URL ne peut pas valoir null, seulement être absent.
        forme.pop("nul", None)
        nom = parametre["name"].lower() if parametre["in"] == "header" else parametre["name"]
        formes[parametre["in"], nom] = (parametre.get("required", False), forme)
    return formes


def _contenu(document: dict, contenu: dict) -> dict:
    formes = {}
    for media, valeur in contenu.items():
        if media in ("application/json", "application/problem+json"):
            formes[media] = _forme(valeur["schema"])
        elif media == "multipart/form-data":
            schema = _suivre(document, valeur["schema"])
            formes[media] = (sorted(schema["properties"]), sorted(schema["required"]))
        else:
            formes[media] = "binaire ou flux"
    return formes


def _operations(document: dict, prefixe: str = "") -> dict:
    operations = {}
    for chemin, elements in document["paths"].items():
        for methode in METHODES & elements.keys():
            op = elements[methode]
            corps = op.get("requestBody")
            operations[methode.upper(), chemin.removeprefix(prefixe)] = {
                "operationId": op["operationId"],
                "tags": op["tags"],
                "securite": sorted(nom for regle in op.get("security", document.get("security", [])) for nom in regle),
                "parametres": _parametres(document, elements.get("parameters", []), op.get("parameters", [])),
                "corps": corps and (corps.get("required", False), _contenu(document, corps["content"])),
                "reponses": {
                    code: _contenu(document, _suivre(document, reponse).get("content", {}))
                    for code, reponse in op["responses"].items()
                },
            }
    return operations


@pytest.fixture(scope="module")
def contrat() -> dict:
    return yaml.safe_load(Reglages().OPENAPI_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def code() -> dict:
    app = creer_app()
    document = get_openapi(title="", version="", routes=app.routes, separate_input_output_schemas=False)
    for modele in (schemas.Probleme,):
        schema = modele.model_json_schema(ref_template="#/components/schemas/{model}")
        document["components"]["schemas"] |= schema.pop("$defs") | {modele.__name__: schema}
    return document


def test_memes_operations(contrat: dict, code: dict) -> None:
    assert _operations(code, PREFIXE).keys() == _operations(contrat).keys()


def test_operations_identiques(contrat: dict, code: dict) -> None:
    attendues, reelles = _operations(contrat), _operations(code, PREFIXE)
    ecarts = {
        f"{' '.join(op)} · {partie}": {"contrat": attendues[op][partie], "code": reelles[op][partie]}
        for op in attendues.keys() & reelles.keys()
        for partie in attendues[op]
        if attendues[op][partie] != reelles[op][partie]
    }
    assert ecarts == {}


def test_schemas_identiques(contrat: dict, code: dict) -> None:
    attendus = {nom: _forme(x) for nom, x in contrat["components"]["schemas"].items()}
    # FastAPI donne un nom technique au formulaire d'envoi de photo ; il est comparé avec son opération.
    reels = {n: _forme(x) for n, x in code["components"]["schemas"].items() if not n.startswith("Body_")}
    assert reels.keys() == attendus.keys()
    ecarts = {n: {"contrat": attendus[n], "code": reels[n]} for n in attendus if attendus[n] != reels[n]}
    assert ecarts == {}


def test_securite_identique(contrat: dict, code: dict) -> None:
    def forme(document: dict) -> dict:
        return {n: _forme(x) for n, x in document["components"]["securitySchemes"].items()}

    assert forme(code) == forme(contrat)


def test_toute_erreur_est_un_probleme(contrat: dict) -> None:
    assert creer_api().responses.keys() == {"default"}
    for op, description in _operations(contrat).items():
        assert description["reponses"]["default"] == {"application/problem+json": {"$ref": "Probleme"}}, op
