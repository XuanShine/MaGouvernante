import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError, api } from '../services/api'
import {
  cacheProgramme,
  countPendingActions,
  enqueuePendingAction,
  getCachedProgramme,
  listPendingActions,
  removePendingAction,
} from '../services/offline'
import { SseClient } from '../services/sse'
import type {
  CategorieIncident,
  FicheChambre,
  GraviteIncident,
  ProgrammeJour,
  StatutMenage,
} from '../types/api'
import { todayLocalIso } from '../utils/labels'
import { useAuthStore } from './auth'

export interface ToastNotice {
  id: number
  text: string
  kind: 'info' | 'success' | 'warning' | 'error'
}

export const useMenageStore = defineStore('menage', () => {
  const programme = ref<ProgrammeJour | null>(null)
  const selectedDate = ref(todayLocalIso())
  const loading = ref(false)
  const fromCache = ref(false)
  const online = ref(typeof navigator !== 'undefined' ? navigator.onLine : true)
  const pendingCount = ref(0)
  const toast = ref<ToastNotice | null>(null)

  const sse = new SseClient()
  let sseRefreshTimer: number | null = null
  let toastTimer: number | null = null
  let listenersBound = false

  function showToast(text: string, kind: ToastNotice['kind'] = 'info') {
    toast.value = { id: Date.now(), text, kind }
    if (toastTimer) window.clearTimeout(toastTimer)
    toastTimer = window.setTimeout(() => {
      toast.value = null
    }, 3800)
  }

  function bindNetworkListeners() {
    if (listenersBound || typeof window === 'undefined') return
    listenersBound = true
    window.addEventListener('online', () => {
      online.value = true
      void syncPending().then(() => loadProgramme())
    })
    window.addEventListener('offline', () => {
      online.value = false
    })
  }

  async function refreshPendingCount() {
    const auth = useAuthStore()
    pendingCount.value = await countPendingActions(auth.hotel?.id)
  }

  async function loadProgramme(dateStr = selectedDate.value): Promise<void> {
    bindNetworkListeners()
    const auth = useAuthStore()
    if (!auth.hotel) return
    selectedDate.value = dateStr
    loading.value = true

    try {
      const data = await api.getProgramme(dateStr)
      programme.value = data
      fromCache.value = false
      online.value = true
      await cacheProgramme(data)
      await refreshPendingCount()
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError) {
        online.value = false
        const cached = await getCachedProgramme(auth.hotel.id, dateStr)
        if (cached) {
          programme.value = cached
          fromCache.value = true
        }
        await refreshPendingCount()
      } else {
        throw err
      }
    } finally {
      loading.value = false
    }
  }

  function applyFicheIntoProgramme(updated: FicheChambre) {
    if (!programme.value) return
    for (const etage of programme.value.etages) {
      const idx = etage.chambres.findIndex((c) => c.chambre_id === updated.chambre_id)
      if (idx !== -1) {
        etage.chambres[idx] = updated
        etage.nb_pretes = etage.chambres.filter((c) => c.statut_menage === 'prete').length
      }
    }
    const all = programme.value.etages.flatMap((e) => e.chambres)
    programme.value.resume = {
      ...programme.value.resume,
      total: all.length,
      a_faire: all.filter((c) => c.statut_menage === 'a_faire').length,
      en_cours: all.filter((c) => c.statut_menage === 'en_cours').length,
      a_controler: all.filter((c) => c.statut_menage === 'a_controler').length,
      pretes: all.filter((c) => c.statut_menage === 'prete').length,
      ne_pas_deranger: all.filter((c) => c.statut_menage === 'ne_pas_deranger').length,
      refus_recouche: all.filter((c) => c.statut_menage === 'refus_recouche').length,
      hors_service: all.filter((c) => c.statut_menage === 'hors_service').length,
    }
  }

  async function transitionRoom(
    chambreId: number,
    nouveauStatut: StatutMenage,
    opts?: { commentaire?: string; via_nfc?: boolean; tag_token?: string | null; date?: string },
  ): Promise<{ fiche: FicheChambre | null; queued: boolean }> {
    const auth = useAuthStore()
    const targetDate = opts?.date || selectedDate.value
    const body = {
      nouveau_statut: nouveauStatut,
      commentaire: opts?.commentaire ?? '',
      via_nfc: opts?.via_nfc ?? false,
      tag_token: opts?.tag_token ?? null,
    }

    try {
      const updated = await api.transitionStatut(chambreId, body, targetDate)
      applyFicheIntoProgramme(updated)
      if (programme.value) {
        await cacheProgramme(programme.value)
      }
      return { fiche: updated, queued: false }
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError && auth.hotel) {
        online.value = false
        await enqueuePendingAction({
          kind: 'transition',
          hotel_id: auth.hotel.id,
          chambre_id: chambreId,
          date_jour: targetDate,
          payload: body,
        })
        await refreshPendingCount()
        const cached = await getCachedProgramme(auth.hotel.id, targetDate)
        if (cached) programme.value = cached
        showToast('Action enregistrée hors-ligne (synchronisation auto dès reconnexion)', 'warning')
        return { fiche: null, queued: true }
      }
      throw err
    }
  }

  async function updateNote(chambreId: number, notesMenage: string, date?: string): Promise<boolean> {
    const auth = useAuthStore()
    const targetDate = date || selectedDate.value
    try {
      const updated = await api.updateNoteMenage(chambreId, notesMenage, targetDate)
      applyFicheIntoProgramme(updated)
      return false
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError && auth.hotel) {
        online.value = false
        await enqueuePendingAction({
          kind: 'note',
          hotel_id: auth.hotel.id,
          chambre_id: chambreId,
          date_jour: targetDate,
          payload: { notes_menage: notesMenage },
        })
        await refreshPendingCount()
        showToast('Note enregistrée hors-ligne', 'warning')
        return true
      }
      throw err
    }
  }

  async function createIncident(
    payload: {
      chambre_id: number
      date_jour?: string
      categorie: CategorieIncident
      gravite: GraviteIncident
      titre: string
      description: string
      bloquer_chambre: boolean
    },
    photos: File[] = [],
  ): Promise<{ queued: boolean }> {
    const auth = useAuthStore()
    const targetDate = payload.date_jour || selectedDate.value
    try {
      const incident = await api.createIncident({ ...payload, date_jour: targetDate })
      for (const file of photos) {
        await api.uploadPhotoIncident(incident.id, file)
      }
      return { queued: false }
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError && auth.hotel) {
        online.value = false
        await enqueuePendingAction({
          kind: 'incident',
          hotel_id: auth.hotel.id,
          chambre_id: payload.chambre_id,
          date_jour: targetDate,
          payload: { ...payload, date_jour: targetDate },
        })
        await refreshPendingCount()
        showToast(
          photos.length > 0
            ? 'Incident enregistré hors-ligne (ajoutez la photo une fois reconnectée)'
            : 'Incident enregistré hors-ligne',
          'warning',
        )
        return { queued: true }
      }
      throw err
    }
  }

  async function syncPending(): Promise<void> {
    const auth = useAuthStore()
    if (!auth.hotel) return
    const items = await listPendingActions(auth.hotel.id)
    if (items.length === 0) {
      pendingCount.value = 0
      return
    }

    let synced = 0
    for (const item of items) {
      if (item.id == null) continue
      try {
        if (item.kind === 'transition') {
          await api.transitionStatut(
            item.chambre_id,
            item.payload as {
              nouveau_statut: StatutMenage
              commentaire?: string
              via_nfc?: boolean
              tag_token?: string | null
            },
            item.date_jour,
          )
        } else if (item.kind === 'note') {
          await api.updateNoteMenage(item.chambre_id, String(item.payload.notes_menage ?? ''), item.date_jour)
        } else if (item.kind === 'incident') {
          await api.createIncident(
            item.payload as {
              chambre_id: number
              date_jour?: string
              categorie: CategorieIncident
              gravite: GraviteIncident
              titre: string
              description: string
              bloquer_chambre: boolean
            },
          )
        }
        await removePendingAction(item.id)
        synced += 1
      } catch (err) {
        if (err instanceof ApiError && err.isNetworkError) {
          online.value = false
          break
        }
        // Conflit métier ou transition devenue invalide : retirer l'action obsolète
        await removePendingAction(item.id)
        showToast(err instanceof ApiError ? `Synchro ignorée : ${err.detail}` : 'Action hors-ligne ignorée', 'warning')
      }
    }

    await refreshPendingCount()
    if (synced > 0) {
      showToast(`${synced} action(s) hors-ligne synchronisée(s)`, 'success')
    }
  }

  function startSse(onAnyEvent?: () => void) {
    sse.connect((evt) => {
      if (evt.type === 'connected') return
      if (sseRefreshTimer) window.clearTimeout(sseRefreshTimer)
      sseRefreshTimer = window.setTimeout(() => {
        void loadProgramme(selectedDate.value)
        onAnyEvent?.()
      }, 250)
    })
  }

  function stopSse() {
    sse.disconnect()
    if (sseRefreshTimer) {
      window.clearTimeout(sseRefreshTimer)
      sseRefreshTimer = null
    }
  }

  return {
    programme,
    selectedDate,
    loading,
    fromCache,
    online,
    pendingCount,
    toast,
    showToast,
    refreshPendingCount,
    loadProgramme,
    transitionRoom,
    updateNote,
    createIncident,
    syncPending,
    startSse,
    stopSse,
  }
})
