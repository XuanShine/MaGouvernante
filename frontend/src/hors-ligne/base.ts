import { type DBSchema, type IDBPDatabase, openDB } from 'idb'
import { ref } from 'vue'

interface Commun {
  /** Sert de clé d'idempotence : renvoyer la même opération ne la fait pas deux fois. */
  cle: string
  utilisateur_id: number
  hotel_id: number
  /** Tel qu'on l'affiche : « Chambre 101 », ou « Hors chambre ». */
  emplacement: string
  jour: string
  effectue_le: string
  etat: 'attente' | 'refusee'
  erreur?: string
}

export interface Brouillon {
  note: string
  urgent: boolean
  photos: Blob[]
}

/** Des signalements à créer, puis leurs photos à envoyer une à une. L'avancement permet de reprendre. */
interface Depot {
  signalements: Brouillon[]
  signalement_ids?: number[]
  photos_envoyees: number
}

export type ActionSignalement = { nature: 'signalement' } & Depot

export type ActionChambre =
  | { nature: 'cocher'; champs: { parti?: boolean; ne_pas_deranger?: boolean } }
  | { nature: 'commencer' }
  | { nature: 'finir' }
  | { nature: 'annuler' }
  | ({ nature: 'verification'; pret: boolean; note: string } & Depot)

export type Action = ActionChambre | ActionSignalement

/** Seul un signalement peut se faire hors d'une chambre. */
export type NouvelleOperation = Commun &
  ((ActionChambre & { chambre_id: number }) | (ActionSignalement & { chambre_id: number | null }))
export type Operation = NouvelleOperation & { numero: number }

interface Schema extends DBSchema {
  operations: { key: number; value: Operation }
  cache: { key: string; value: unknown }
}

/** Après un rechargement, le navigateur ne signale plus qu'un autre onglet bloque : on ne l'attend pas davantage. */
const PATIENCE_MS = 2_000

/** Vrai tant qu'un onglet d'une ancienne version tient la base : on ne peut ni la lire ni y écrire. */
export const baseBloquee = ref(false)

let ouverture: Promise<IDBPDatabase<Schema>> | undefined

function base() {
  ouverture ??= new Promise((donner, refuser) => {
    // Attendre la fermeture de l'autre onglet laisserait l'application sur une page blanche.
    const renoncer = () => {
      baseBloquee.value = true
      refuser(new Error('Un ancien onglet tient la base locale'))
    }
    const minuterie = setTimeout(renoncer, PATIENCE_MS)
    ouvrir(renoncer).then(
      (db) => {
        clearTimeout(minuterie)
        ouverture = Promise.resolve(db)
        baseBloquee.value = false
        donner(db)
      },
      (erreur) => {
        clearTimeout(minuterie)
        ouverture = undefined
        baseBloquee.value = false
        refuser(erreur)
      },
    )
  })
  return ouverture
}

/** Aboutit même après un blocage, dès que l'autre onglet est fermé. */
function ouvrir(blocked: () => void) {
  return openDB<Schema>('mg-terrain', 3, {
    upgrade(db, ancienne, _nouvelle, transaction) {
      if (ancienne === 2) {
        // Les programmes gardés n'ont plus la bonne forme. Les actions en attente, elles, restent valables.
        void transaction.objectStore('cache').clear()
        return
      }
      // Les actions de la version 1 n'existent plus sur le serveur : elles seraient toutes refusées.
      for (const magasin of [...db.objectStoreNames]) db.deleteObjectStore(magasin)
      db.createObjectStore('operations', { keyPath: 'numero', autoIncrement: true })
      db.createObjectStore('cache')
    },
    blocked,
    // Un autre onglet, plus récent, change la base : il attendrait tant que celle-ci reste ouverte.
    blocking(_actuelle, _voulue, evenement) {
      ouverture = undefined
      ;(evenement.target as IDBDatabase).close()
    },
    // Le navigateur peut fermer la base (mémoire, mise à jour) : on la rouvrira au prochain accès.
    terminated: () => (ouverture = undefined),
  })
}

export async function ajouterOperation(operation: NouvelleOperation): Promise<Operation> {
  const numero = await (await base()).add('operations', operation as Operation)
  return { ...operation, numero }
}

export async function listerOperations(utilisateurId: number): Promise<Operation[]> {
  const toutes = await (await base()).getAll('operations')
  return toutes.filter((o) => o.utilisateur_id === utilisateurId)
}

export async function majOperation(operation: Operation): Promise<void> {
  await (await base()).put('operations', operation)
}

export async function retirerOperation(numero: number): Promise<void> {
  await (await base()).delete('operations', numero)
}

/** Le cache est un confort : s'il est indisponible, l'application continue avec le réseau. */
export async function lireCache<T>(cle: string): Promise<T | undefined> {
  try {
    return (await (await base()).get('cache', cle)) as T | undefined
  } catch {
    return undefined
  }
}

export async function ecrireCache(cle: string, valeur: unknown): Promise<void> {
  try {
    await (await base()).put('cache', valeur, cle)
  } catch (erreur) {
    console.warn('Cache local indisponible', erreur)
  }
}

export async function purgerCache(aRetirer: (cle: string) => boolean = () => true): Promise<void> {
  try {
    const db = await base()
    const cles = await db.getAllKeys('cache')
    await Promise.all(cles.filter(aRetirer).map((cle) => db.delete('cache', cle)))
  } catch (erreur) {
    console.warn('Cache local indisponible', erreur)
  }
}
