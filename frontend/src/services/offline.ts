import { openDB, type DBSchema, type IDBPDatabase } from 'idb'
import type {
  CategorieIncident,
  ChambreDetail,
  GraviteIncident,
  ProgrammeJour,
  StatutMenage,
} from '../types/api'

export interface PendingAction {
  id?: number
  kind: 'transition' | 'note' | 'incident'
  hotel_id: number
  chambre_id: number
  date_jour: string
  payload: Record<string, unknown>
  created_at: string
}

interface MaGouvernanteDb extends DBSchema {
  programmes: {
    key: string
    value: ProgrammeJour
  }
  room_details: {
    key: string
    value: ChambreDetail
  }
  nfc_index: {
    key: string
    value: { token: string; hotel_id: number; chambre_id: number }
  }
  pending_actions: {
    key: number
    value: PendingAction
    indexes: { 'by-hotel': number }
  }
}

let dbPromise: Promise<IDBPDatabase<MaGouvernanteDb>> | null = null

function getDb() {
  if (!dbPromise) {
    dbPromise = openDB<MaGouvernanteDb>('ma-gouvernante-offline', 1, {
      upgrade(db) {
        db.createObjectStore('programmes')
        db.createObjectStore('room_details')
        db.createObjectStore('nfc_index')
        const store = db.createObjectStore('pending_actions', { keyPath: 'id', autoIncrement: true })
        store.createIndex('by-hotel', 'hotel_id')
      },
    })
  }
  return dbPromise
}

export async function cacheProgramme(prog: ProgrammeJour): Promise<void> {
  const db = await getDb()
  const key = `${prog.hotel_id}:${prog.date_jour}`
  await db.put('programmes', JSON.parse(JSON.stringify(prog)), key)

  const tx = db.transaction('nfc_index', 'readwrite')
  for (const item of prog.nfc_index) {
    await tx.store.put(
      { token: item.token, hotel_id: prog.hotel_id, chambre_id: item.chambre_id },
      item.token,
    )
  }
  await tx.done
}

export async function getCachedProgramme(hotelId: number, date: string): Promise<ProgrammeJour | undefined> {
  const db = await getDb()
  return db.get('programmes', `${hotelId}:${date}`)
}

export async function cacheRoomDetail(hotelId: number, detail: ChambreDetail): Promise<void> {
  const db = await getDb()
  const key = `${hotelId}:${detail.chambre.id}:${detail.fiche.date_jour}`
  await db.put('room_details', JSON.parse(JSON.stringify(detail)), key)
}

export async function getCachedRoomDetail(
  hotelId: number,
  chambreId: number,
  date: string,
): Promise<ChambreDetail | undefined> {
  const db = await getDb()
  return db.get('room_details', `${hotelId}:${chambreId}:${date}`)
}

export async function resolveTokenOffline(
  token: string,
): Promise<{ token: string; hotel_id: number; chambre_id: number } | undefined> {
  const db = await getDb()
  return db.get('nfc_index', token)
}

export async function enqueuePendingAction(action: Omit<PendingAction, 'id' | 'created_at'>): Promise<number> {
  const db = await getDb()
  const item: PendingAction = {
    ...action,
    payload: JSON.parse(JSON.stringify(action.payload)),
    created_at: new Date().toISOString(),
  }
  const id = await db.add('pending_actions', item)
  await applyOptimisticUpdate(db, item)
  return id
}

async function applyOptimisticUpdate(db: IDBPDatabase<MaGouvernanteDb>, action: PendingAction): Promise<void> {
  const progKey = `${action.hotel_id}:${action.date_jour}`
  const prog = await db.get('programmes', progKey)
  if (prog) {
    for (const etage of prog.etages) {
      const fiche = etage.chambres.find((c) => c.chambre_id === action.chambre_id)
      if (!fiche) continue
      if (action.kind === 'transition') {
        fiche.statut_menage = action.payload.nouveau_statut as StatutMenage
        fiche.action_principale = null
      } else if (action.kind === 'note') {
        fiche.notes_menage = String(action.payload.notes_menage ?? '')
      } else if (action.kind === 'incident') {
        fiche.incidents_ouverts_count += 1
        if (action.payload.bloquer_chambre) {
          fiche.statut_menage = 'hors_service'
          fiche.hors_service = true
        }
      }
      etage.nb_pretes = etage.chambres.filter((c) => c.statut_menage === 'prete').length
    }
    await db.put('programmes', prog, progKey)
  }

  const detailKey = `${action.hotel_id}:${action.chambre_id}:${action.date_jour}`
  const detail = await db.get('room_details', detailKey)
  if (detail) {
    if (action.kind === 'transition') {
      detail.fiche.statut_menage = action.payload.nouveau_statut as StatutMenage
      detail.fiche.action_principale = null
    } else if (action.kind === 'note') {
      detail.fiche.notes_menage = String(action.payload.notes_menage ?? '')
    } else if (action.kind === 'incident') {
      detail.fiche.incidents_ouverts_count += 1
      detail.incidents_ouverts.unshift({
        id: -Date.now(),
        hotel_id: action.hotel_id,
        chambre_id: action.chambre_id,
        chambre_nom: detail.chambre.nom,
        fiche_jour_id: detail.fiche.fiche_id,
        signale_par_user_id: null,
        signale_par_nom: 'En attente de synchro',
        categorie: (action.payload.categorie as CategorieIncident) || 'autre',
        gravite: (action.payload.gravite as GraviteIncident) || 'mineur',
        statut: 'ouvert',
        titre: String(action.payload.titre ?? ''),
        description: String(action.payload.description ?? ''),
        bloquer_chambre: Boolean(action.payload.bloquer_chambre),
        resolu_par_user_id: null,
        resolu_par_nom: null,
        commentaire_resolution: '',
        cree_le: action.created_at,
        resolu_le: null,
        photos: [],
      })
    }
    await db.put('room_details', detail, detailKey)
  }
}

export async function listPendingActions(hotelId?: number): Promise<PendingAction[]> {
  const db = await getDb()
  const all = hotelId
    ? await db.getAllFromIndex('pending_actions', 'by-hotel', hotelId)
    : await db.getAll('pending_actions')
  return all.sort((a, b) => (a.id ?? 0) - (b.id ?? 0))
}

export async function removePendingAction(id: number): Promise<void> {
  const db = await getDb()
  await db.delete('pending_actions', id)
}

export async function countPendingActions(hotelId?: number): Promise<number> {
  const list = await listPendingActions(hotelId)
  return list.length
}
