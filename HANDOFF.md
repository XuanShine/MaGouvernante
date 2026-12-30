# Reprendre le projet

Ce que le code ne dit pas tout seul. Pour démarrer : [README](README.md). Pour l'API : [le contrat](api/openapi.yaml).

## Où trouver quoi

| Endroit | Contenu |
|---|---|
| `api/openapi.yaml` | Le contrat, écrit à la main |
| `api/cas-statut.json` | Les cas du calcul de statut, joués par les tests du serveur et de l'interface |
| `backend/src/ma_gouvernante/regles.py` | Qui peut faire quoi, et comment se calcule le statut d'une fiche |
| `…/routes/` | Une fonction par opération ; `lire_programme` ↔ `lireProgramme` |
| `…/services/` | Règles partagées par plusieurs routes |
| `…/contexte.py` | Hôtel de l'URL, rôle, écriture dans l'historique. Toute route d'hôtel passe par là |
| `frontend/src/api/` | Client HTTP et types générés |
| `frontend/src/hors-ligne/` | File d'attente et base IndexedDB |
| `frontend/src/domaine/` | Fonctions pures : statut, projection, préparation, dates, libellés |

## Décisions à préserver

**Hôtel.** Il est dans l'URL, jamais mémorisé côté serveur. Un hôtel sans accès répond 404, comme s'il n'existait pas.

**Super-administrateur.** Il crée les hôtels et les administrateurs, et choisit qui administre quoi. Il n'est membre
d'aucun hôtel, donc toute adresse d'hôtel lui répond 404 ; seule exception, changer `actif`. La commande `super-admin`
refuse un compte qui travaille dans un hôtel.

**Comptes.** Un hôtel ne crée que des comptes neufs, qui ne servent que chez lui. Il ne peut pas faire venir quelqu'un
d'un autre hôtel : avant, l'identifiant suffisait, et montrait son nom et son e-mail. Seul un administrateur peut avoir
plusieurs hôtels, et seul le super-administrateur en décide. Un hôtel ne peut alors pas modifier ce compte (nom, mot de
passe) : il entrerait ainsi dans les autres. L'identifiant reste unique pour toute l'installation, car la connexion ne
demande pas l'hôtel : un hôtel peut donc apprendre qu'un identifiant est pris, mais pas par qui.

**Session web.** Cookie HttpOnly. Le jeton n'est jamais donné au JavaScript ; seul `mode: jeton` (application native)
le renvoie.

**Pointage.** Une personne dont le rôle pointe n'est présente que si son dernier pointage du jour est `in`. Sinon le
serveur refuse tout ce qui touche à l'hôtel (`pointage_requis`), sauf pointer ; l'interface ne montre que les deux boutons.
L'heure est celle du serveur, donc pointer demande le réseau. Seule la direction choisit les rôles : une gouvernante
pourrait sinon se dispenser elle-même. Ce contrôle est dans `contexte.py` ; le direct, qui n'y passe pas, l'appelle aussi.

**Fiche.** Une au plus par chambre et par jour. Pas de fiche : rien de prévu, et lire ne la crée pas. Un ménage non
fait n'est pas reporté au lendemain.

**Statut.** Jamais enregistré, toujours calculé depuis les ménages et les vérifications. Une vérification vaut pour les
ménages commencés avant elle. Ce calcul existe deux fois, `regles.py` et `statut.ts` : ajouter tout nouveau cas dans
`api/cas-statut.json`, les deux le joueront.

**Vérifier est facultatif.** Une chambre faite peut être donnée (`prete`), même si la gouvernante n'est pas passée.
Changer le type d'une fiche déjà faite ne la remet pas à faire : c'est la gouvernante qui la marque « À refaire ».

**Répartir.** Une chambre peut être confiée à plusieurs personnes : elle est alors dans la liste de chacune, et dès que
l'une l'a faite, elle l'est pour toutes. Confier un étage ajoute ou retire des personnes sans toucher aux autres déjà
prévues ; modifier une fiche remplace toute sa liste. Le temps prévu affiché par personne est partagé.

**Ménage.** Chaque personne a le sien, même à deux dans la chambre : elle est faite quand tous ont fini. Une
vérification termine ceux qui sont encore en cours.

**Préparer la journée.** L'écran s'ouvre sur le jour même avant l'heure de planification de l'hôtel (18 h par défaut,
**Réglages → Hôtel**), sur le lendemain à partir d'elle. La date est écrite dans l'adresse : une fois l'écran ouvert,
elle ne bouge plus. Seuls les champs modifiés partent, pour que deux personnes puissent préparer la même journée.

**Droits par rôle.** Trois droits se règlent dans **Réglages → Rôles** (`regles.REGLABLES`) : préparer la liste, affecter,
modifier les chambres. Le choix est gardé sur l'hôtel (`roles_…`) et vaut aussi pour les clés API. Les autres droits sont
fixes, dont `roles.configurer`, réservé à la direction : elle peut donc toujours revenir en arrière. Préparer comprend
toujours « client parti » et « ne pas déranger ». Dans le code, demander une permission, jamais un rôle.

**Clés API.** Une clé a un ou plusieurs rôles, choisis à la création ; `regles.permissions_de` additionne leurs droits.
Une clé ne pointe pas. Ce qu'elle fait n'a pas de personne pour auteur : un ménage commencé
par une clé peut donc être terminé par une autre. Une clé Direction peut tout, y compris créer d'autres clés.

**Plusieurs chambres.** L'interface calcule la liste des numéros (`serie.ts`) ; le serveur reçoit des noms et crée tout
ou rien (`POST /chambres/lot`).

**Ordre des chambres.** Dans un étage, par `ordre`, puis par numéro. Tant que rien n'est rangé, toutes ont le même
`ordre`. Une fois l'étage rangé à la main, une chambre qui y arrive va à la fin. Le PMS ne change cet ordre que s'il
envoie `ordre`. On ne glisse pas une chambre vers un autre étage : cela se fait dans sa fiche, pour éviter les erreurs.

**Signalement.** La chambre est facultative ; sans elle, la note dit où. Il ne change jamais le statut d'une chambre.
Toute l'équipe peut y ajouter des notes, même une fois réglé ; le texte d'origine ne bouge pas. « C'est réglé » avec une
note fait les deux en une seule requête.

**Note d'une fiche.** Elle peut nommer un client : son texte n'entre jamais dans l'historique.

**Photos.** Servies par l'API après contrôle d'accès. Ne jamais exposer `MEDIA_DIR` en fichiers statiques.

**Historique.** Une seule table sert aux personnes, au direct et au PMS. Son numéro est le curseur.
Sous PostgreSQL, un verrou par hôtel garantit que les numéros deviennent visibles dans l'ordre ; sans lui, un lecteur
pourrait sauter une ligne.

## Hors-ligne

Toute action de terrain (ménage, vérification, client parti, signalement et photos) est d'abord écrite sur le
téléphone, puis envoyée, même en ligne : il n'y a qu'un seul chemin. L'écran montre
`projeter(programme reçu, actions en attente)`.

- Chaque action porte une clé d'idempotence : la renvoyer ne la refait pas.
- Elle porte aussi l'heure à laquelle elle a été faite : c'est celle-là qui compte, pas celle de l'envoi.
- Réseau coupé, session expirée, départ pointé, panne : l'action attend. Refus définitif : elle reste visible, marquée « refusée »,
  jusqu'à ce que la personne en prenne connaissance.
- `projection.ts` imite `services/fiches.py`. Si l'un change, changer l'autre.
- Ce qui n'est pas encore envoyé porte un identifiant négatif.
- Le service worker ne doit jamais répondre pour `/api/`.

Préparer, répartir, annoter ou régler un signalement et les réglages demandent le réseau.

## Pièges

- Le serveur tourne en un seul processus : le frein à la connexion et le réveil du direct sont en mémoire. Avec
  plusieurs, le direct marcherait encore, mais avec jusqu'à 15 s de retard.
- Un flux de direct ne doit pas garder de connexion à la base ouverte (testé).
- Sous SQLite, une migration recopie la table puis supprime l'ancienne. `alembic/env.py` coupe les clés étrangères
  pendant ce temps : sinon, modifier `signalement` effacerait toutes les photos (testé dans `test_migrations.py`).
- SQLite rend des dates sans fuseau : passer par `DateHeureUTC` pour toute nouvelle colonne.
- Un « jour » est une date dans le fuseau de l'hôtel. Côté interface, `jourDans(fuseau)`, jamais la date du téléphone.

## Reste à faire

- Essai réel sur iPhone et Android.
- Pastilles NFC sur les portes : retirées pour l'instant, à la demande de l'hôtel. L'ancienne version est dans
  l'historique Git (`c380dc0`).
- Connecteur côté MaReceptionniste, qui appelle MaGouvernante et jamais l'inverse (il est souvent derrière une box).
  **Ne modifier aucun fichier de `/home/xuan/Projects/MaReceptionniste`** tant que cette phase n'est pas lancée.
- Application native (Capacitor) si le besoin se confirme : utiliser `mode: jeton` et `CORS_ORIGINS`.
