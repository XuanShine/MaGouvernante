# MaGouvernante

Application de gestion de gouvernante hôtelière **indépendante**, **multi-hôtels**, conçue en **PWA mobile-first** (Android & iOS) avec support **NFC** et mode **hors-ligne**, prête pour un futur empaquetage **Capacitor** et un pilotage API par `MaRéceptionniste` (Phase 2).

## Stack

- **Backend** : Python 3.12+, FastAPI, SQLModel, Alembic, PostgreSQL (prod) / SQLite WAL (dev local), SSE temps réel, Pillow (WebP).
- **Frontend** : Vue 3, TypeScript, Vite, Tailwind CSS, Pinia, `vite-plugin-pwa`, IndexedDB (`idb`), Web NFC (Android) + URL NDEF universelle `/t/<token>` (iOS & Android) + QR code de secours.
- **Déploiement** : Docker Compose + PostgreSQL + Caddy (HTTPS automatique).

## Développement local

### 1. Backend
```bash
cd backend
uv sync
uv run alembic upgrade head
uv run python -m ma_gouvernante.seed
uv run uvicorn ma_gouvernante.main:app --reload --port 8000
```

Comptes de démonstration créés par le seed :
- Super-admin : `superadmin` / `admin1234`
- Admin hôtel : `admin` / `admin1234`
- Gouvernante : `gouvernante` / `gouv1234`
- Femmes de ménage : `marie` / `marie1234`, `sophie` / `sophie1234`

### 2. Frontend PWA
```bash
cd frontend
npm install
npm run dev
```

Ouvrir `http://localhost:5173`.

## Production (Docker Compose + Caddy HTTPS)

```bash
cp .env.example .env
# Éditer .env (POSTGRES_PASSWORD, DOMAIN, PUBLIC_BASE_URL)
docker compose up -d --build
# Optionnel : initialiser des données de démo
docker compose exec backend python -m ma_gouvernante.seed
```

## Serveur de test (Docker mono-conteneur + SQLite + Tailscale)

```bash
cp .env.sqlite.example .env
# Éditer .env (PUBLIC_BASE_URL=https://<machine>.<tailnet>.ts.net:8443)
docker compose -f docker-compose.sqlite.yml up -d --build
# Optionnel : initialiser des données de démo
docker compose -f docker-compose.sqlite.yml exec app python -m ma_gouvernante.seed
# Exposer en HTTPS sur Tailscale (port dédié 8443)
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8090
```

## Tests & Qualité

```bash
cd backend
uv run ruff check .
uv run pytest -v

cd ../frontend
npx vue-tsc --noEmit
npm run build
```
