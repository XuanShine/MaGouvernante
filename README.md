# MaGouvernante

Le ménage d'un hôtel, chambre par chambre : programme du jour, avancement, contrôle, incidents avec photos.
Multi-hôtels, pastilles NFC sur les portes, utilisable sans réseau dans les étages.

## L'API d'abord

[`api/openapi.yaml`](api/openapi.yaml) est la source de vérité. L'application web n'a aucune route
privée : un client mobile ou un logiciel de réception (PMS) disposent exactement de la même API.

- Le serveur publie ce contrat et est testé contre lui : une route, un champ ou une limite qui diffère
  fait échouer `backend/tests/test_contrat.py`.
- Les types TypeScript sont générés depuis lui.

**Pour changer l'API** : modifier `api/openapi.yaml`, lancer `make types`, puis adapter le serveur et l'interface
jusqu'à ce que `make verifier` passe. Documentation interactive : `/api/v1/docs`.

## Développer

Il faut [uv](https://docs.astral.sh/uv/) et Node 24. Aucun fichier `.env` n'est nécessaire.

```bash
make installer
make demo        # base SQLite locale et hôtel de démonstration (affiche les comptes)
make api         # http://localhost:8000
make web         # http://localhost:5173, dans un second terminal
make -j verifier # style, tests du serveur et de l'interface, contrat, compilation
```

Les tests du serveur utilisent SQLite. Pour les lancer sur PostgreSQL, comme en production :

```bash
docker run --rm -d --name mg-tests -e POSTGRES_PASSWORD=test -p 127.0.0.1:55432:5432 postgres:16-alpine
cd backend && TEST_DATABASE_URL=postgresql+psycopg://postgres:test@localhost:55432/postgres uv run pytest -q
```

La base indiquée est vidée à chaque test.

## Déployer

Le HTTPS est obligatoire : sans lui, ni cookie de session, ni hors-ligne, ni NFC. L'adresse choisie est écrite
sur les pastilles ; en changer oblige à les réencoder.

**Serveur avec un nom de domaine** (PostgreSQL et Caddy) :

```bash
cp .env.example .env   # DOMAIN et POSTGRES_PASSWORD
docker compose up -d --build
docker compose exec app python -m ma_gouvernante super-admin <identifiant>
```

**Un seul conteneur** (SQLite, HTTPS par Tailscale) :

```bash
cp .env.sqlite.example .env   # PUBLIC_BASE_URL
docker compose -f docker-compose.sqlite.yml up -d --build
docker compose -f docker-compose.sqlite.yml exec app python -m ma_gouvernante super-admin <identifiant>
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8090
```

La commande `super-admin` demande un mot de passe. Relancée sur un compte existant, elle le remplace.
Dans l'application, ce compte crée ensuite l'hôtel, ses chambres et son équipe.

À sauvegarder : la base (volume `pg_data`, ou `app_data` avec SQLite) et les photos (`media_data`, ou `app_data`).

> **Version 0.1** : sa base n'est pas reprise. Sur une ancienne base, le démarrage s'arrête à la migration sans
> rien modifier. Partir de volumes neufs.

## Relier un logiciel de réception

Une personne de la direction crée une clé dans **Réglages → Clés API**. Le logiciel l'envoie en
`Authorization: Bearer mg_…` :

| Besoin | Appel (sous `/api/v1/hotels/{id}`) |
|---|---|
| Envoyer le parc de chambres | `PUT /chambres` |
| Envoyer le programme d'un jour | `PUT /programmes/{jour}` |
| Suivre les chambres prêtes et les incidents | `GET /evenements?apres={curseur}` |

Au premier programme envoyé, l'hôtel passe en « programme piloté » : il ne se modifie plus à la main, sauf la
répartition du travail. L'avancement du ménage n'est jamais écrasé par un nouvel envoi.
