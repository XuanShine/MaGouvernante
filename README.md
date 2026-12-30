# MaGouvernante

Le ménage d'un hôtel, chambre par chambre. La réception prépare la journée du lendemain, la gouvernante confie les
étages à une ou plusieurs personnes et vérifie, l'équipe commence et termine ses ménages, tout le monde signale ce qui ne va pas, avec des photos.
Utilisable sans réseau dans les étages.

| Rôle | Préparer la journée | Répartir | Ménages | Vérifier | Signaler | Régler un signalement | Équipe et chambres |
|---|---|---|---|---|---|---|---|
| Direction | oui | oui | oui | oui | oui | oui | oui |
| Gouvernante | oui | oui | oui | oui | oui | oui | oui |
| Réception | oui | | | | oui | | |
| Ménage | | | oui | | oui | | |
| Maintenance | | | | | oui | oui | |

**Plusieurs hôtels.** Chacun est séparé : il ne voit ni les chambres, ni l'équipe, ni les signalements des autres.

- Le **super-administrateur** crée les hôtels et les comptes administrateurs, et affecte ces comptes aux hôtels. Il
  n'entre dans aucun hôtel.
- L'**administrateur d'un hôtel** (rôle Direction) crée les comptes de son équipe et leur donne un rôle, dans
  **Réglages → Équipe**.

**Pointage.** La direction choisit dans **Réglages → Rôles** les rôles qui pointent : au départ, Ménage et Gouvernante.
Ces personnes n'ont accès à l'application qu'entre leur arrivée et leur départ, pointés chaque jour dans **Réglages**.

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

Le HTTPS est obligatoire : sans lui, ni cookie de session, ni hors-ligne.

**Serveur avec un nom de domaine** (PostgreSQL et Caddy) :

```bash
cp .env.example .env   # DOMAIN et POSTGRES_PASSWORD
docker compose up -d --build
docker compose exec app python -m ma_gouvernante super-admin <identifiant>
```

**Un seul conteneur** (SQLite, HTTPS par Tailscale) :

```bash
cp .env.sqlite.example .env
docker compose -f docker-compose.sqlite.yml up -d --build
docker compose -f docker-compose.sqlite.yml exec app python -m ma_gouvernante super-admin <identifiant>
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8090
```

La commande `super-admin` demande un mot de passe. Relancée sur le même compte, elle le remplace.
Dans l'application, ce compte crée ensuite l'hôtel, puis son administrateur, qui crée les chambres et l'équipe.

> **Depuis une version où le super-administrateur travaillait dans les hôtels** : il n'y a plus accès. Après la mise à
> jour, s'y connecter pour donner un administrateur à chaque hôtel qui n'en a pas.

À sauvegarder : la base (volume `pg_data`, ou `app_data` avec SQLite) et les photos (`media_data`, ou `app_data`).

> **Versions 0.1 et 1.0** : leur base n'est pas reprise. Sur une ancienne base, le démarrage s'arrête à la migration
> sans rien modifier. Partir de volumes neufs.

## Relier un logiciel de réception

Une personne de la direction crée une clé dans **Réglages → Clés API**, avec le rôle **Réception**. Le logiciel
l'envoie en `Authorization: Bearer mg_…` :

| Besoin | Appel (sous `/api/v1/hotels/{id}`) |
|---|---|
| Envoyer le parc de chambres | `PUT /chambres` |
| Préparer un jour | `PATCH /programmes/{jour}` |
| Dire qu'un client est parti | `PATCH /programmes/{jour}/fiches/{chambre_id}` |
| Suivre les chambres prêtes et les signalements | `GET /historique?apres={curseur}` |

La clé a les droits de la réception, tels qu'ils sont réglés dans **Réglages → Rôles** : si la réception n'y peut plus
modifier les chambres ou préparer la liste, le logiciel non plus. Pour un autre usage, une clé peut avoir d'autres
rôles, ou plusieurs à la fois : leurs droits s'ajoutent. Seuls les champs envoyés changent :
l'équipe peut compléter la même journée à la main, et l'avancement du ménage n'est jamais écrasé.
Une chambre est à donner quand sa fiche porte `prete: true`.
