# HANDOFF — MaGouvernante

Document de reprise complet du projet **MaGouvernante** destiné à tout développeur ou assistant IA reprenant le dépôt `/home/xuan/Projects/MaGouvernante`.

---

## 1. Vision produit & décisions d'architecture validées

### Contexte
- **MaGouvernante** est une application de gestion de gouvernante hôtelière **indépendante** de **MaReceptionniste** (`/home/xuan/Projects/MaReceptionniste`), pouvant être utilisée de façon 100 % autonome par n'importe quel établissement.
- En **Phase 2** (non encore codée), `MaReceptionniste` pourra piloter `MaGouvernante` via une API REST dédiée : `MaReceptionniste` restera **maître** sur le parc de chambres et le programme du jour, tandis que `MaGouvernante` restera maître sur l'avancement terrain du ménage et les incidents.
- **Ne modifier aucun fichier de `/home/xuan/Projects/MaReceptionniste`** tant que la Phase 2 n'est pas lancée.

### Décisions techniques et métier arrêtées avec l'utilisateur
1. **Multi-hôtels** : isolation stricte par `hotel_id` dès la V1, avec support de comptes multi-établissements (`MembreHotel`) et de comptes super-administrateurs (`User.est_super_admin`).
2. **Accessible en ligne** : déploiement cible en Docker Compose + PostgreSQL 16 + Caddy (HTTPS automatique indispensable pour PWA, Web NFC et appareil photo). Développement local immédiat possible avec SQLite (mode WAL).
3. **Stack retenue (Chemin A — PWA évolutive vers natif Capacitor)** :
   - **Backend** : Python 3.12+, **FastAPI**, **SQLModel**, **Alembic**, **PostgreSQL** (`psycopg[binary]`) / SQLite WAL, **Argon2id** (`argon2-cffi`), **Pillow** (WebP), **SSE** (temps réel).
   - **Frontend** : **Vue 3** + TypeScript + Vite + Tailwind CSS v4 + Pinia + `vue-router` + `vite-plugin-pwa` (Workbox) + `idb` (IndexedDB hors-ligne) + `qrcode`.
   - **Pourquoi pas Flet ni NiceGUI** : NiceGUI et Flet serveur dépendent d'une WebSocket permanente (inadapté aux coupures Wi-Fi dans les étages) ; Flet WASM/Pyodide a un démarrage trop lent au scan NFC ; Flet mobile compilé demande quand même un wrapper Dart pour le NFC et alourdit le déploiement initial sur iOS. La PWA Vue 3 fonctionne immédiatement sur Android & iOS sans store et pourra être empaquetée avec **Capacitor** ultérieurement sur la même base de code.
4. **Stratégie NFC pour parc mixte Android + iPhone (pastilles NTAG213/215)** :
   - Matériel visé : pastilles NFC 13,56 MHz (NTAG213/215, version *anti-métal / on-metal* si collées sur encadrement métallique).
   - Socle universel **Android + iPhone** : chaque pastille porte une **URL NDEF** `https://<domaine>/t/<token>` contenant un jeton opaque aléatoire.
   - **Bonus Android (Chrome/Edge HTTPS)** : Web NFC (`NDEFReader`) permet à la fois de scanner directement dans l'app ouverte (sans popup système, avec vibration) et **d'encoder une pastille vierge en 1 tap** depuis `AdminNfcView.vue`.
   - **iPhone** : iOS lit l'URL NDEF nativement écran allumé (bannière → ouvre `/t/<token>` dans la PWA) ; pour l'encodage depuis un iPhone, copie de l'URL prévue pour une appli tierce (*NFC Tools*).
   - **Filet de secours** : génération d'un **QR code** portant la même URL `/t/<token>`.
   - **Comportement au scan (option `a`)** : le scan ne déclenche jamais de transition silencieuse ; il ouvre **`RoomDetailView.vue`** (détails chambre) avec un **gros bouton d'action contextuel** adapté au rôle et au statut courant.
5. **Workflow de contrôle paramétrable** : réglé par hôtel via `Hotel.controle_gouvernante_obligatoire` (contrôle gouvernante obligatoire ON/OFF).
6. **Périmètre V1 implémenté** :
   - Étages, chambres (avec détails permanents), pastilles NFC, utilisateurs (`admin`, `gouvernante`, `femme_de_menage`, `maintenance`), programme du jour manuel, statuts ménage, fiche *Détails Chambre*, signalement d'incidents avec photos WebP et blocage chambre, mode hors-ligne IndexedDB.

---

## 2. Arborescence complète du projet

```text
/home/xuan/Projects/MaGouvernante
├── .env.example
├── .gitignore
├── Caddyfile
├── Dockerfile
├── HANDOFF.md
├── README.md
├── docker-compose.yml
├── backend/
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_initial.py
│   ├── src/ma_gouvernante/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── deps.py
│   │   ├── main.py
│   │   ├── media.py
│   │   ├── models.py
│   │   ├── realtime.py
│   │   ├── schemas.py
│   │   ├── security.py
│   │   ├── seed.py
│   │   ├── services.py
│   │   ├── workflow.py
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── auth.py
│   │       ├── hotels.py
│   │       ├── incidents.py
│   │       ├── menage.py
│   │       ├── nfc.py
│   │       ├── structure.py
│   │       └── users.py
│   └── tests/
│       ├── conftest.py
│       ├── test_auth_multihotel.py
│       ├── test_incidents.py
│       ├── test_nfc_and_detail.py
│       └── test_workflow.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── public/icons/
    │   ├── apple-touch-icon.png
    │   ├── icon-192.png
    │   └── icon-512.png
    └── src/
        ├── App.vue
        ├── env.d.ts
        ├── main.ts
        ├── style.css
        ├── components/
        │   └── AppShell.vue
        ├── router/
        │   └── index.ts
        ├── services/
        │   ├── api.ts
        │   ├── nfc.ts
        │   ├── offline.ts
        │   └── sse.ts
        ├── stores/
        │   ├── auth.ts
        │   └── menage.ts
        ├── types/
        │   └── api.ts
        ├── utils/
        │   └── labels.ts
        └── views/
            ├── AdminEquipeView.vue
            ├── AdminNfcView.vue
            ├── AdminParametresView.vue
            ├── AdminStructureView.vue
            ├── DashboardView.vue
            ├── IncidentsView.vue
            ├── LoginView.vue
            ├── NfcScanView.vue
            └── RoomDetailView.vue
```

---

## 3. Modèles de données (`backend/src/ma_gouvernante/models.py`)

### Enums (`StrEnum`)
- **`RoleHotel`** : `admin`, `gouvernante`, `femme_de_menage`, `maintenance`
- **`CategorieMenage`** : `enchainement`, `arrivee`, `depart`, `recouche`, `bloquee`, `libre` *(aligné 1:1 sur `_construire_menage` de `MaReceptionniste`)*
- **`StatutMenage`** : `a_faire`, `en_cours`, `a_controler`, `prete`, `ne_pas_deranger`, `refus_recouche`, `hors_service`
- **`OrigineDonnee`** : `manuel`, `pms`
- **`TypeAction`** : `scan_nfc`, `changement_statut`, `affectation`, `reprise_demandee`, `incident_cree`, `incident_resolu`, `forcage_pms`
- **`CategorieIncident`** : `plomberie`, `electricite`, `mobilier`, `climatisation`, `serrurerie`, `proprete`, `linge`, `autre`
- **`GraviteIncident`** : `mineur`, `majeur`, `bloquant`
- **`StatutIncident`** : `ouvert`, `en_cours`, `resolu`, `ignore`

### Les 13 tables SQLModel
| Table | Classe | Rôle & contraintes principales |
|---|---|---|
| `hotel` | `Hotel` | Établissement (`slug` unique), `fuseau_horaire`, `controle_gouvernante_obligatoire`, `afficher_nom_client`, `pilotage_pms_actif`, `pms_source`, `actif` |
| `user` | `User` | Utilisateur (`identifiant` unique, `email` optionnel, `password_hash`, `pin_hash` réservé usage futur, `est_super_admin`, `actif`) |
| `membre_hotel` | `MembreHotel` | Rattachement multi-hôtels (`UniqueConstraint("hotel_id", "user_id")`, `role`, `actif`) |
| `session_auth` | `SessionAuth` | Sessions mobiles longue durée révocables (`token_hash` unique SHA-256, `hotel_actif_id`, `expire_le`, `revoquee_le`) |
| `cle_api` | `CleApi` | Table prête pour la Phase 2 (clés API par hôtel pour le PMS maître) |
| `etage` | `Etage` | Étages (`UniqueConstraint("hotel_id", "numero")`, `libelle`, `ordre`) |
| `chambre` | `Chambre` | Référentiel + détails permanents (`UniqueConstraint("hotel_id", "nom")`, index unique partiel `uq_chambre_hotel_external_id` sur `(hotel_id, external_id)` où `external_id IS NOT NULL`, `equipements` JSON, `notes_permanentes`, `statut_courant`, `hors_service`, `active`) |
| `tag_nfc` | `TagNfc` | Pastilles NFC (`token` unique indexé, `uid_materiel`, `emplacement`, `actif`, `dernier_scan_le`) |
| `fiche_chambre_jour` | `FicheChambreJour` | Une ligne par `(chambre_id, date_jour)` avec **2 couches** : **Programme** (`source_programme`, `categorie`, `depart_fait`, `arrivee_faite`, `heure_check_out`, `heure_check_in`, `adultes`, `enfants`, `nom_client`, `etiquettes` JSON, `consignes_reception`, `bloquee_pms`, `prioritaire`, `programme_sync_le`) et **Terrain** (`statut_menage`, `assignee_user_id`, `notes_menage`, `debut_menage_le`, `fin_menage_le`, `valide_le`, `valide_par_user_id`, `dernier_scan_nfc_le`, `statut_modifie_le`, `force_par_pms_le`) |
| `historique_action` | `HistoriqueAction` | Traçabilité des scans NFC, transitions, affectations, incidents et forçages PMS |
| `incident` | `Incident` | Signalements (`categorie`, `gravite`, `statut`, `bloquer_chambre`, `resolu_par_user_id`, `commentaire_resolution`) |
| `photo_incident` | `PhotoIncident` | Métadonnées des images WebP stockées sous `MEDIA_DIR/hotel_<id>/` |
| `evenement_sortant` | `EvenementSortant` | Outbox append-only (`chambre_id`, `external_chambre_id`, `type_evenement`, `payload` JSON) prête pour `GET /api/v1/events` en Phase 2 |

Migration initiale synchronisée avec `alembic check` : `backend/alembic/versions/0001_initial.py`.

---

## 4. Endpoints API V1 implémentés

### Santé & SPA
- `GET /api/health` → `{"status": "ok"}`
- `GET /{full_path:path}` → sert `frontend/dist` (fichiers statiques + fallback `index.html` pour `/t/<token>`, en excluant `/api/*`).

### Authentification (`/api/auth` — `routers/auth.py`)
- `POST /api/auth/login` : pose cookie HttpOnly `mg_session` **et** renvoie `token` dans `AuthMeOut` (support Bearer / Capacitor).
- `POST /api/auth/logout` : révoque la session et supprime le cookie.
- `GET /api/auth/me` : session, hôtel actif, rôle et liste des hôtels accessibles.
- `POST /api/auth/hotel` : bascule d'hôtel actif pour les comptes multi-hôtels.
- `GET /api/auth/sessions` & `DELETE /api/auth/sessions/{session_id}` : liste et révocation de ses propres sessions.

### Hôtels & Paramètres (`routers/hotels.py`)
- `GET /api/super-admin/hotels`, `POST /api/super-admin/hotels`, `PATCH /api/super-admin/hotels/{hotel_id}` (super-admin).
- `GET /api/hotel/parametres` (tout membre), `PATCH /api/hotel/parametres` (`admin` / `gouvernante` : `nom`, `fuseau_horaire`, `controle_gouvernante_obligatoire`, `afficher_nom_client`).

### Équipe (`/api/equipe` — `routers/users.py`)
- `GET /api/equipe`, `POST /api/equipe`, `PATCH /api/equipe/{membre_id}`, `POST /api/equipe/{membre_id}/revoquer-sessions` (`admin` / `gouvernante` ; seule une personne `admin` ou super-admin peut créer/modifier un `admin`).

### Structure (`routers/structure.py`)
- `GET/POST/PATCH/DELETE /api/etages` (suppression bloquée en `409` si des chambres référencent l'étage).
- `GET/POST/PATCH/DELETE /api/chambres` (`DELETE` effectue un archivage doux `active=False` ; `PATCH` synchronise `hors_service` avec `statut_courant` et la fiche du jour).

### NFC (`/api/nfc` — `routers/nfc.py`)
- `GET /api/nfc/tags`, `POST /api/nfc/chambres/{chambre_id}/tags`, `PATCH /api/nfc/tags/{tag_id}`, `DELETE /api/nfc/tags/{tag_id}` (révocation `actif=False`).
- `GET /api/nfc/resolve/{token}` : authentifié, vérifie `tag.actif` et `tag.hotel_id`, met à jour `dernier_scan_le`, crée la fiche du jour si absente, écrit `HistoriqueAction(type_action=scan_nfc, via_nfc=True)`, publie SSE `scan_nfc`.

### Ménage & Programme (`routers/menage.py`)
- `GET /api/menage/programme?date=YYYY-MM-DD` : génère idempotentement les `FicheChambreJour` manquantes, renvoie étages, chambres, compteurs `resume`, `assignees` et `nfc_index` (cache offline).
- `PUT /api/menage/fiches/{chambre_id}?date=YYYY-MM-DD` (`admin` / `gouvernante` ; retourne `409` si `hotel.pilotage_pms_actif` sur les champs programme, tout en laissant modifier `assignee_user_id` et `notes_menage`).
- `PATCH /api/menage/fiches/{chambre_id}/note?date=YYYY-MM-DD` (tout membre de l'hôtel).
- `POST /api/menage/affectations` (`admin` / `gouvernante` : affectation par `chambre_ids` ou `etage_id`).
- `POST /api/menage/fiches/{chambre_id}/transition?date=YYYY-MM-DD` : applique la matrice `workflow.py`, met à jour les horodatages, synchronise `Chambre.statut_courant` si date du jour de l'hôtel, journalise `HistoriqueAction`, émet `EvenementSortant` si l'état PMS (`pret`/`non_pret`) change, et diffuse SSE.
- `GET /api/chambres/{chambre_id}/detail?date=YYYY-MM-DD` : fiche complète (chambre, étage, fiche du jour, incidents ouverts + photos, tags NFC, 20 dernières actions).
- `GET /api/events/stream` : flux SSE filtré par `hotel_id` (keepalive 25 s).

### Incidents (`/api/incidents` — `routers/incidents.py`)
- `GET /api/incidents` (filtres `statut`, `gravite`, `chambre_id`).
- `POST /api/incidents` (si `bloquer_chambre=True`, passe la chambre et sa fiche du jour en `hors_service` + émet `EvenementSortant`).
- `PATCH /api/incidents/{incident_id}` (`admin` / `gouvernante` / `maintenance` ; la résolution d'un incident bloquant ou `debloquer_chambre=True` remet la chambre en `a_faire` s'il n'y a pas d'autre incident bloquant ouvert).
- `POST /api/incidents/{incident_id}/photos` (multipart upload <= 10 Mo →Pillow EXIF + thumbnail 1600 px + WebP).
- `GET /api/incidents/photos/{photo_id}` (vérifie `photo.hotel_id == auth.hotel.id`, sert `image/webp`).

---

## 5. Règles métier, sécurité et mode hors-ligne à préserver

1. **Isolation multi-hôtels** : toutes les routes passent par `get_hotel_auth` / `require_roles` dans `deps.py` et vérifient `objet.hotel_id == auth.hotel.id` avant lecture ou écriture (retour `404` si autre hôtel).
2. **Confidentialité NFC & médias** :
   - `/t/<token>` côté client exige une session authentifiée ; sans session, la garde Vue Router redirige vers `/login?redirect=/t/<token>`.
   - Ne **jamais** monter `MEDIA_DIR` avec `StaticFiles` : les photos doivent passer par `GET /api/incidents/photos/{photo_id}`.
3. **RGPD nom client** : `services.masquer_nom_client_si_requis()` masque `nom_client` aux rôles `femme_de_menage` et `maintenance` tant que `hotel.afficher_nom_client` vaut `False`.
4. **Matrice workflow (`backend/src/ma_gouvernante/workflow.py`)** :
   - `femme_de_menage` :
     - `a_faire` → `[en_cours, ne_pas_deranger, refus_recouche]`
     - `en_cours` → `[a_controler, a_faire, ne_pas_deranger, refus_recouche]` si `controle_gouvernante_obligatoire=True`, sinon `[prete, a_controler, a_faire, ne_pas_deranger, refus_recouche]`
     - `ne_pas_deranger` → `[en_cours, refus_recouche, a_faire]`
     - `refus_recouche` → `[a_faire, en_cours]`
     - `a_controler` / `prete` / `hors_service` → `[]`
   - `gouvernante` & `admin` : transitions vers tout statut différent de l'actuel.
   - `maintenance` : `hors_service` → `[a_faire]` uniquement.
   - Mapping PMS (`etat_pms_depuis_statut`) : `prete` → `"pret"`, tous les autres statuts → `"non_pret"`.
5. **Mode hors-ligne PWA (`frontend/src/services/offline.ts` + `stores/menage.ts`)** :
   - `getProgramme()` met en cache le programme du jour et alimente la table IndexedDB `nfc_index` (`token → chambre_id`).
   - `NfcScanView.vue` résout `/api/nfc/resolve/{token}` et bascule sur `resolveTokenOffline(token)` si erreur réseau.
   - `RoomDetailView.vue` lit le cache `room_details` ou reconstruit un repli depuis le programme en cache si la fiche n'a pas encore été ouverte en ligne.
   - Les transitions, notes et incidents texte faits hors-ligne sont empilés dans `pending_actions` (avec mise à jour optimiste locale) et rejoués automatiquement au retour de l'événement `online`. *(Limite connue V1 : les photos d'incidents prises hors-ligne ne sont pas encore stockées en Blob dans IndexedDB.)*

---

## 6. Plan d'intégration Phase 2 (`MaReceptionniste` maître → `MaGouvernante`)

Cette phase **n'est pas encore implémentée** et doit se faire dans un second temps :

1. **Topologie réseau** : `MaReceptionniste` (souvent hébergée sur le réseau local de l'hôtel, derrière la box) **initie tous les appels HTTPS sortants** vers `MaGouvernante` en ligne via une clé API stockée dans `CleApi` (`Authorization: Bearer <cle_api>`). Aucun port à ouvrir sur le réseau de l'hôtel.
2. **Briques déjà prêtes côté `MaGouvernante`** :
   - `CleApi` (`cle_hash`, `hotel_id`, `actif`, `derniere_utilisation_le`)
   - `Hotel.pilotage_pms_actif` et `Hotel.pms_source`
   - `Chambre.external_id` + index unique partiel `(hotel_id, external_id)`
   - `FicheChambreJour` scindée en couche Programme (`programme_sync_le`, `force_par_pms_le`, `source_programme`) et couche Terrain (jamais écrasée par un re-push du programme)
   - `EvenementSortant` (outbox séquentielle `id`, `hotel_id`, `chambre_id`, `external_chambre_id`, `type_evenement`, `payload`)
3. **Endpoints API Phase 2 à ajouter dans `MaGouvernante`** (nouveau router `/api/v1/...` + dépendance d'auth par `CleApi`) :
   - `PUT /api/v1/chambres/sync` : upsert des chambres/étages par `external_id` (`Chambre.id` côté `MaReceptionniste`), archivage doux (`active=False`) des chambres absentes sans casser `TagNfc` ni l'historique.
   - `PUT /api/v1/programme/{date}` : idempotent ; reçoit les fiches du jour calquées sur `_construire_menage` (`src/ma_receptionniste/dashboard.py`), met à jour uniquement la couche Programme et active `pilotage_pms_actif`.
   - `POST /api/v1/chambres/{external_id}/etat` : permet à `MaReceptionniste` de forcer `pret` ou `non_pret` (avec mise à jour de `force_par_pms_le`).
   - `GET /api/v1/events?after_id={cursor}` : renvoie les entrées `EvenementSortant` de l'hôtel (`chambre_etat_change`, `incident_bloquant_cree`, `incident_bloquant_resolu`).
4. **Côté `MaReceptionniste` (plus tard)** : ajouter un worker asynchrone (même pattern que `disponibilites_wubook.py`) qui pousse le catalogue/programme sur changement (`saisie.py`) et poll `GET /api/v1/events?after_id=...` toutes les 15–30 s pour mettre à jour `Chambre.etat` (`pret` / `non_pret`).

---

## 7. Commandes de développement, tests et comptes de démo

### Backend
```bash
cd /home/xuan/Projects/MaGouvernante/backend
uv sync
uv run ruff check .
uv run pytest -v

# Base locale SQLite + migrations + seed idempotent
uv run alembic upgrade head
uv run alembic check
uv run python -m ma_gouvernante.seed
uv run uvicorn ma_gouvernante.main:app --reload --port 8000
```

### Frontend PWA
```bash
cd /home/xuan/Projects/MaGouvernante/frontend
npm install
npx vue-tsc --noEmit
npm run build   # génère dist/index.html, dist/manifest.webmanifest et dist/sw.js
npm run dev     # proxy /api -> http://127.0.0.1:8000
```

### Comptes de démonstration créés par `ma_gouvernante.seed`
Hôtel démo : **Hôtel Le Panorama** (`slug: panorama`, `controle_gouvernante_obligatoire=True`, 3 étages, 8 chambres, 1 pastille NFC par chambre, 1 incident ouvert).
- Super-admin : `superadmin` / `admin1234`
- Admin hôtel : `admin` / `admin1234`
- Gouvernante : `gouvernante` / `gouv1234`
- Femmes de ménage : `marie` / `marie1234`, `sophie` / `sophie1234`

---

## 8. État actuel, vérifications et prochaines étapes

### État au moment du handoff
- **V1 complète codée et vérifiée** :
  - `uv run ruff check .` → `All checks passed!`
  - `uv run pytest -v` → **6/6 tests passés** (`test_auth_multihotel.py`, `test_workflow.py`, `test_nfc_and_detail.py`, `test_incidents.py`).
  - `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`) et double exécution de `ma_gouvernante.seed` → **OK**.
  - `npx vue-tsc --noEmit` et `npm run build` → **0 erreur**, `dist/index.html`, `dist/manifest.webmanifest` et `dist/sw.js` générés.
  - Smoke test `uvicorn` avec `FRONTEND_DIST_DIR=../frontend/dist` → `/api/health` (`200`), `/` (`200`), `/t/demo-token` (`200`), `/manifest.webmanifest` (`200`), `/api/inexistant` (`404`), login et `/api/menage/programme` (`200`, 8 chambres).
- **Git** : dépôt initialisé sur la branche `main` mais **aucun commit créé pour l'instant** (tous les fichiers sont non suivis, prêts pour un commit initial propre).

### Pièges techniques connus à garder en tête
- **SQLite / PostgreSQL datetimes** : SQLite retourne des `datetime` naïfs ; toujours passer par `deps.ensure_utc()` avant de comparer avec `datetime.now(UTC)`.
- **SQLite FK** : `ondelete="CASCADE" / "RESTRICT" / "SET NULL"` n'est actif que grâce au `PRAGMA foreign_keys=ON` exécuté dans `db.py` à chaque connexion.
- **JSON SQLModel** : utiliser `sqlalchemy.JSON` (jamais `postgresql.JSONB`) avec `default_factory` pour garder la compatibilité SQLite + PostgreSQL.
- **Workbox SPA fallback** : conserver `navigateFallbackDenylist: [/^\/api\//]` dans `vite.config.ts` pour que le Service Worker n'intercepte jamais les appels API ni le flux SSE.
- **Tests multi-utilisateurs** : `tests/conftest.py` appelle `client.cookies.clear()` dans `auth_headers()` après `/api/auth/login` pour éviter les fuites de cookie `mg_session` entre utilisateurs sur un même `TestClient`.

### Prochaines étapes suggérées
1. Faire le commit initial Git dans `/home/xuan/Projects/MaGouvernante`.
2. Tester en conditions réelles derrière HTTPS (`docker compose up -d --build` avec Caddy) sur smartphones **Android** et **iPhone** avec des pastilles **NTAG213/215**.
3. Enrichissements terrain éventuels (selon retours utilisateurs) : stockage Blob des photos dans IndexedDB en mode hors-ligne, checklists par chambre, bascule rapide par `pin_hash` sur smartphone partagé, ou empaquetage **Capacitor** (App Store / Play Store + plugins natifs NFC/Push).
4. **Phase 2** : implémenter les endpoints `/api/v1/*` authentifiés par `CleApi` dans `MaGouvernante` et le connecteur sortant dans `MaReceptionniste`.
