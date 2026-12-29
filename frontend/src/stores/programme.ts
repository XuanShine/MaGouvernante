import { defineStore } from 'pinia'
import { computed, ref, shallowRef, watch } from 'vue'
import { ErreurApi, ErreurReseau, api, joignable, obtenir } from '../api/client'
import type { Chambre, FicheMenage, LigneHistorique, Programme, Signalement } from '../api/types'
import { decaler, jourDans } from '../domaine/dates'
import { projeter } from '../domaine/projection'
import { type ActionChambre, ecrireCache, lireCache, purgerCache } from '../hors-ligne/base'
import { useAvis } from './avis'
import { useFile } from './file'
import { horloge } from './horloge'
import { useSession } from './session'

const REGROUPEMENT_MS = 250
const REOUVERTURE_MS = 15_000

interface Garde {
  programme: Programme
  lu_le: string
}

export interface Ligne {
  chambre: Chambre
  /** Nulle quand il n'y a rien de prévu dans la chambre ce jour-là. */
  fiche: FicheMenage | null
  signalements: Signalement[]
  enAttente: boolean
}
export type LigneAvecFiche = Ligne & { fiche: FicheMenage }

export const useProgramme = defineStore('programme', () => {
  const session = useSession()
  const file = useFile()
  const avis = useAvis()

  // ── Jour affiché ──
  const aujourdhui = computed(() => jourDans(session.fuseau, horloge.value))
  const jourChoisi = ref<string | null>(null)
  const jour = computed(() => jourChoisi.value ?? aujourdhui.value)
  function choisirJour(voulu: string) {
    // « Aujourd'hui » n'est pas une date fixe : passé minuit, l'écran suit.
    jourChoisi.value = voulu === aujourdhui.value ? null : voulu
  }

  // ── Données ──
  const serveur = shallowRef<Programme | null>(null)
  const luLe = ref<string | null>(null)
  const erreur = ref('')

  const contexte = computed(() =>
    session.hotel && session.utilisateurId !== null && !session.doitPointer
      ? { hotel: session.hotel.id, prefixe: `${session.utilisateurId}:${session.hotel.id}` }
      : null,
  )
  const cible = computed(() => (contexte.value ? `programme:${contexte.value.prefixe}:${jour.value}` : null))

  const moi = computed(() => ({ utilisateur_id: session.utilisateurId ?? 0, nom: session.compte?.nom ?? '' }))
  const programme = computed(() => (serveur.value ? projeter(serveur.value, file.operations, moi.value) : null))
  const lignes = computed<Ligne[]>(() => {
    if (!programme.value) return []
    const { chambres, signalements } = programme.value
    const fiches = new Map(programme.value.fiches.map((f) => [f.chambre_id, f]))
    const attente = new Set(file.enAttente.map((o) => o.chambre_id))
    return chambres.map((chambre) => ({
      chambre,
      fiche: fiches.get(chambre.id) ?? null,
      signalements: signalements.filter((s) => s.chambre_id === chambre.id),
      enAttente: attente.has(chambre.id),
    }))
  })

  function garder() {
    const cle = cible.value
    if (!cle || !serveur.value) return
    void ecrireCache(cle, { programme: serveur.value, lu_le: luLe.value ?? '' } satisfies Garde)
    const limite = decaler(aujourdhui.value, -1)
    void purgerCache((c) => c.startsWith('programme:') && c.slice(-10) < limite)
  }

  async function charger() {
    const cle = cible.value
    if (!cle || !contexte.value) return
    try {
      const lu = await obtenir(
        api.GET('/hotels/{hotel_id}/programmes/{jour}', {
          params: { path: { hotel_id: contexte.value.hotel, jour: jour.value } },
        }),
      )
      if (cle !== cible.value) return
      serveur.value = lu
      luLe.value = new Date().toISOString()
      erreur.value = ''
      garder()
    } catch (e) {
      if (cle !== cible.value) return
      erreur.value = e instanceof Error ? e.message : ''
      if (e instanceof ErreurReseau) return
      // Accès retiré ou hôtel désactivé : relire le compte fait quitter cet hôtel.
      if (e instanceof ErreurApi && e.status === 404) await session.actualiser()
      throw e
    }
  }

  function fusionner(recues: FicheMenage[]) {
    if (!serveur.value) return
    const fiches = new Map(serveur.value.fiches.map((f) => [f.chambre_id, f]))
    for (const fiche of recues) if (fiche.jour === serveur.value.jour) fiches.set(fiche.chambre_id, fiche)
    serveur.value = { ...serveur.value, fiches: [...fiches.values()] }
    garder()
  }

  // ── Direct ──
  let flux: EventSource | null = null
  let reouverture: ReturnType<typeof setTimeout> | undefined
  let relecture: ReturnType<typeof setTimeout> | undefined

  /** Plusieurs changements rapprochés ne donnent qu'une relecture. */
  function relireBientot() {
    clearTimeout(relecture)
    relecture = setTimeout(() => charger().catch(() => {}), REGROUPEMENT_MS)
  }

  function surLigne({ action, details }: LigneHistorique) {
    if (action === 'hotel.modifie') void session.actualiser().catch(() => {})
    if (details.jour === undefined || details.jour === jour.value) relireBientot()
  }

  function fermerFlux() {
    clearTimeout(reouverture)
    flux?.close()
    flux = null
  }

  function ouvrirFlux() {
    fermerFlux()
    if (!contexte.value || !serveur.value) return
    const ouvert = new EventSource(
      `/api/v1/hotels/${contexte.value.hotel}/historique/flux?apres=${serveur.value.curseur}`,
    )
    flux = ouvert
    ouvert.onopen = () => {
      joignable.value = true
      void file.vider()
    }
    ouvert.onmessage = (message) => surLigne(JSON.parse(message.data) as LigneHistorique)
    ouvert.onerror = () => {
      // Le navigateur se reconnecte seul, sauf si le serveur a refusé : on reprend alors du début.
      if (ouvert.readyState === EventSource.CLOSED && flux === ouvert) {
        reouverture = setTimeout(reprendre, REOUVERTURE_MS)
      }
    }
  }

  /** Remet tout à jour : retour du réseau, téléphone rallumé, flux fermé. */
  async function reprendre() {
    horloge.value = Date.now()
    // Sans pointage, aucun direct ne dit que l'arrivée a été pointée ailleurs.
    if (session.doitPointer) await session.actualiser().catch(() => {})
    if (!contexte.value) return
    await charger().catch(() => {})
    if (!flux || flux.readyState === EventSource.CLOSED) ouvrirFlux()
    void file.vider()
  }

  watch(
    cible,
    async (cle) => {
      serveur.value = null
      luLe.value = null
      erreur.value = ''
      if (!cle) return fermerFlux()
      const garde = await lireCache<Garde>(cle)
      if (cle !== cible.value) return
      if (garde && !serveur.value) {
        serveur.value = garde.programme
        luLe.value = garde.lu_le
      }
      await charger().catch(() => {})
      if (cle === cible.value) ouvrirFlux()
    },
    { immediate: true },
  )

  file.quandReponse(async (operation, fiche) => {
    if (operation.hotel_id !== contexte.value?.hotel) return
    if (fiche) fusionner([fiche])
    // Les nouveaux signalements ne sont pas dans la réponse : on relit avant d'oublier l'action.
    if ('signalements' in operation && operation.signalements.length) await charger().catch(() => {})
  })

  function surveiller() {
    setInterval(() => (horloge.value = Date.now()), 30_000)
    window.addEventListener('online', reprendre)
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') void reprendre()
    })
  }

  // ── Actions de terrain ──
  /** On ne fait pas le ménage à l'avance ; seul l'encadrement complète un jour passé. */
  const jourOuvert = computed(
    () => jour.value === aujourdhui.value || (jour.value < aujourdhui.value && session.peut('verifications.faire')),
  )

  async function agir(chambre: Chambre, action: ActionChambre) {
    try {
      await file.faire(chambre, jour.value, action)
    } catch (e) {
      avis.erreur(e)
    }
  }

  return {
    aujourdhui,
    horloge,
    jour,
    jourOuvert,
    choisirJour,
    programme,
    lignes,
    luLe,
    erreur,
    charger,
    fusionner,
    surveiller,
    agir,
  }
})
