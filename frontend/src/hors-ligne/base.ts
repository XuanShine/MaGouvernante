import { type DBSchema, type IDBPDatabase, openDB } from 'idb'
import type { IncidentCreation, StatutMenage } from '../api/types'

interface Commun {
  /** Sert de clé d'idempotence : renvoyer la même opération ne la fait pas deux fois. */
  cle: string
  utilisateur_id: number
  hotel_id: number
  /** Où, tel qu'on l'affiche : « Chambre 101 », « Couloir, 1er étage ». */
  emplacement: string
  jour: string
  effectue_le: string
  etat: 'attente' | 'refusee'
  erreur?: string
}

type ActionChambre =
  | { nature: 'transition'; vers: StatutMenage; depuis: StatutMenage; commentaire: string; jeton_pastille: string | null }
  | { nature: 'note'; note: string }
  | { nature: 'scan'; jeton: string }

export interface Signalement {
  nature: 'incident'
  corps: Omit<IncidentCreation, 'chambre_id' | 'effectue_le'>
  photos: Blob[]
  /** Avancement de l'envoi : l'incident part d'abord, puis ses photos une à une. */
  incident_id?: number
  photos_envoyees: number
}

export type Action = ActionChambre | Signalement

/** Seul un incident peut avoir lieu hors d'une chambre. */
export type NouvelleOperation = Commun &
  ((ActionChambre & { chambre_id: number }) | (Signalement & { chambre_id: number | null }))
export type Operation = NouvelleOperation & { numero: number }

interface Schema extends DBSchema {
  operations: { key: number; value: Operation }
  cache: { key: string; value: unknown }
}

let ouverture: Promise<IDBPDatabase<Schema>> | undefined

function base() {
  ouverture ??= openDB<Schema>('mg-terrain', 1, {
    upgrade(db) {
      db.createObjectStore('operations', { keyPath: 'numero', autoIncrement: true })
      db.createObjectStore('cache')
    },
    // Le navigateur peut fermer la base (mémoire, mise à jour) : on la rouvrira au prochain accès.
    terminated: () => (ouverture = undefined),
  }).catch((erreur) => {
    ouverture = undefined
    throw erreur
  })
  return ouverture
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
