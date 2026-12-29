# Reprendre le projet

Ce que le code ne dit pas tout seul. Pour démarrer : [README](README.md). Pour l'API : [le contrat](api/openapi.yaml).

## Où trouver quoi

| Endroit | Contenu |
|---|---|
| `api/openapi.yaml` | Le contrat, écrit à la main |
| `backend/src/ma_gouvernante/workflow.py` | Qui peut faire quoi : permissions et changements de statut |
| `…/routes/` | Une fonction par opération ; `lire_programme` ↔ `lireProgramme` |
| `…/services/` | Règles partagées par plusieurs routes |
| `…/contexte.py` | Hôtel de l'URL, rôle, journalisation. Toute route d'hôtel passe par là |
| `frontend/src/api/` | Client HTTP et types générés |
| `frontend/src/hors-ligne/` | File d'attente et base IndexedDB |
| `frontend/src/domaine/` | Fonctions pures : projection, dates, libellés |

## Décisions à préserver

**Hôtel.** Il est dans l'URL, jamais mémorisé côté serveur. Un hôtel sans accès répond 404, comme s'il n'existait pas.

**Comptes.** Un compte peut servir dans plusieurs hôtels. L'encadrement d'un hôtel ne peut modifier un compte (nom,
mot de passe) que si la personne ne travaille que là. Sans cette règle, une gouvernante pouvait rattacher un
super-administrateur à son hôtel et changer son mot de passe : c'était possible en version 0.1.

**Session web.** Cookie HttpOnly. Le jeton n'est jamais donné au JavaScript ; seul `mode: jeton` (application native)
le renvoie.

**Lire n'écrit jamais.** Une chambre sans programme a une fiche par défaut, créée en base à la première modification.

**Hors service** est un état de la chambre, pas un statut de ménage : la remettre en service retrouve son avancement.
Un incident `bloquant` met hors service ; sa résolution remet en service, sauf si une personne l'avait décidé à la main.

**Lieu d'un incident.** Soit une chambre, soit un `lieu` en texte libre (couloir, réception…) avec un étage facultatif.
Hors chambre, `bloquant` veut dire « lieu inutilisable » et ne change l'état d'aucune chambre. Les lieux proposés dans
le formulaire sont dans `libelles.ts` (`LIEUX`).

**Pastilles.** L'adresse `/t/<jeton>` est écrite sur les puces : ne jamais la changer. Scanner ouvre la chambre et
ne change aucun statut. Un scan récent accompagne le changement de statut qui suit (`via_pastille` au journal).

**Nom du client.** Masqué hors encadrement, sauf réglage de l'hôtel. Il n'entre jamais dans le journal.

**Photos.** Servies par l'API après contrôle d'accès. Ne jamais exposer `MEDIA_DIR` en fichiers statiques.

**Journal.** La table `evenement` sert à la fois à l'historique, au direct et au PMS. Son numéro est le curseur.
Sous PostgreSQL, un verrou par hôtel garantit que les numéros deviennent visibles dans l'ordre ; sans lui, un lecteur
pourrait sauter un événement.

## Hors-ligne

Toute action de terrain (statut, note, scan, incident et photos) est d'abord écrite sur le téléphone, puis envoyée, même
en ligne : il n'y a qu'un seul chemin. L'écran montre `projeter(programme reçu, actions en attente)`.

- Chaque action porte une clé d'idempotence : la renvoyer ne la refait pas.
- `depuis` dit quel statut la personne voyait. S'il a changé entre-temps, le serveur refuse.
- Réseau coupé, session expirée, panne : l'action attend. Refus définitif : elle reste visible, marquée « refusée »,
  jusqu'à ce que la personne en prenne connaissance.
- `projection.ts` imite `services/fiches.py`. Si l'un change, changer l'autre.
- Les règles de statut viennent du serveur (`GET …/workflow`) : ne pas les recopier dans l'interface.
- Le service worker ne doit jamais répondre pour `/api/`.

L'encadrement et les réglages demandent le réseau.

## Pièges

- Le serveur tourne en un seul processus : le frein à la connexion et le réveil du direct sont en mémoire. Avec
  plusieurs, le direct marcherait encore, mais avec jusqu'à 15 s de retard.
- Un flux de direct ne doit pas garder de connexion à la base ouverte (testé).
- Sous SQLite, une migration recopie la table puis supprime l'ancienne. `alembic/env.py` coupe les clés étrangères
  pendant ce temps : sinon, modifier `incident` effacerait toutes les photos (testé dans `test_migrations.py`).
- SQLite rend des dates sans fuseau : passer par `DateHeureUTC` pour toute nouvelle colonne.
- Un « jour » est une date dans le fuseau de l'hôtel. Côté interface, `jourDans(fuseau)`, jamais la date du téléphone.

## Reste à faire

- Essai réel sur iPhone et Android avec des pastilles NTAG213/215. L'écriture et la lecture Web NFC n'ont pas pu
  être essayées sans matériel.
- Connecteur côté MaReceptionniste, qui appelle MaGouvernante et jamais l'inverse (il est souvent derrière une box).
  **Ne modifier aucun fichier de `/home/xuan/Projects/MaReceptionniste`** tant que cette phase n'est pas lancée.
- Application native (Capacitor) si le besoin se confirme : utiliser `mode: jeton` et `CORS_ORIGINS`.
