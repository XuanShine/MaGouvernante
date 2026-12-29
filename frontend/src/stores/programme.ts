import { defineStore } from 'pinia'
import { computed, ref, shallowRef, watch } from 'vue'
import { ErreurApi, ErreurReseau, api, joignable, obtenir } from '../api/client'
import type { Chambre, EtapeWorkflow, Evenement, Fiche, Programme, StatutMenage, Workflow } from '../api/types'
import { decaler, jourDans } from '../domaine/dates'
import { projeter } from '../domaine/projection'
import { ecrireCache, lireCache, purgerCache } from '../hors-ligne/base'
import { useAvis } from './avis'
import { useFile } from './file'
import { useSession } from './session'

const REGROUPEMENT_MS = 250
const REOUVERTURE_MS = 15_000
/** Une pastille scannée compte comme preuve de passage pendant ce délai. */
const VALIDITE_SCAN_MS = 10 * 60_000

interface Garde {
  programme: Programme
  lu_le: string
}

export interface Ligne {
  chambre: Chambre
  fiche: Fiche
  enAttente: boolean
}

export const useProgramme = defineStore('programme', () => {
  const session = useSession()
  const file = useFile()
  const avis = useAvis()

  // ── Jour affiché ──
  const horloge = ref(Date.now())
  const aujourdhui = computed(() => jourDans(session.fuseau, horloge.value))
  const jourChoisi = ref<string | null>(null)
  const jour = computed(() => jourChoisi.value ?? aujourdhui.value)
  function choisirJour(voulu: string) {
    // « Aujourd'hui » n'est pas une date fixe : passé minuit, l'écran suit.
    jourChoisi.value = voulu === aujourdhui.value ? null : voulu
  }

  // ── Données ──
  const serveur = shallowRef<Programme | null>(null)
  const workflow = shallowRef<Workflow | null>(null)
  const jetons = shallowRef<Record<string, number>>({})
  const luLe = ref<string | null>(null)
  const erreur = ref('')
  /** Augmente à chaque changement d'incident, pour que les écrans concernés se relisent. */
  const versionIncidents = ref(0)

  const contexte = computed(() =>
    session.hotel && session.utilisateurId !== null
      ? { hotel: session.hotel.id, prefixe: `${session.utilisateurId}:${session.hotel.id}` }
      : null,
  )
  const cible = computed(() => (contexte.value ? `programme:${contexte.value.prefixe}:${jour.value}` : null))

  const programme = computed(() => (serveur.value ? projeter(serveur.value, file.operations) : null))
  const lignes = computed<Ligne[]>(() => {
    if (!programme.value) return []
    const fiches = new Map(programme.value.fiches.map((f) => [f.chambre_id, f]))
    const attente = new Set(file.enAttente.map((o) => o.chambre_id))
    return programme.value.chambres.flatMap((chambre) => {
      const fiche = fiches.get(chambre.id)
      return fiche ? [{ chambre, fiche, enAttente: attente.has(chambre.id) }] : []
    })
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

  function fusionner(fiches: Fiche[]) {
    if (!serveur.value) return
    const nouvelles = new Map(fiches.filter((f) => f.jour === serveur.value!.jour).map((f) => [f.chambre_id, f]))
    if (!nouvelles.size) return
    serveur.value = {
      ...serveur.value,
      fiches: serveur.value.fiches.map((f) => nouvelles.get(f.chambre_id) ?? f),
    }
    garder()
  }

  /** Règles de changement de statut et pastilles : nécessaires hors ligne, donc lues d'avance et gardées. */
  async function chargerReferences() {
    const cle = contexte.value
    if (!cle) return
    const parametres = { params: { path: { hotel_id: cle.hotel } } }
    const cles = { workflow: `workflow:${cle.prefixe}`, jetons: `jetons:${cle.prefixe}` }
    const [w, j] = await Promise.all([
      lireCache<Workflow>(cles.workflow),
      lireCache<Record<string, number>>(cles.jetons),
    ])
    if (cle !== contexte.value) return
    workflow.value = w ?? null
    jetons.value = j ?? {}
    const [etapes, pastilles] = await Promise.all([
      obtenir(api.GET('/hotels/{hotel_id}/workflow', parametres)),
      obtenir(api.GET('/hotels/{hotel_id}/pastilles', parametres)),
    ])
    if (cle !== contexte.value) return
    workflow.value = etapes
    jetons.value = Object.fromEntries(pastilles.map((p) => [p.jeton, p.chambre_id]))
    void ecrireCache(cles.workflow, workflow.value)
    void ecrireCache(cles.jetons, jetons.value)
  }

  // ── Direct ──
  let flux: EventSource | null = null
  let reouverture: ReturnType<typeof setTimeout> | undefined
  let relecture: ReturnType<typeof setTimeout> | undefined

  /** Plusieurs événements rapprochés ne donnent qu'une relecture. */
  function relireBientot() {
    clearTimeout(relecture)
    relecture = setTimeout(() => charger().catch(() => {}), REGROUPEMENT_MS)
  }

  function surEvenement(evenement: Evenement) {
    if (evenement.type.startsWith('incident.')) versionIncidents.value++
    if (evenement.type === 'hotel.modifie') {
      void session.actualiser().catch(() => {})
      void chargerReferences().catch(() => {})
    }
    if (evenement.jour === null || evenement.jour === jour.value) relireBientot()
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
      `/api/v1/hotels/${contexte.value.hotel}/evenements/flux?apres=${serveur.value.curseur}`,
    )
    flux = ouvert
    ouvert.onopen = () => {
      joignable.value = true
      void file.vider()
    }
    ouvert.onmessage = (message) => surEvenement(JSON.parse(message.data) as Evenement)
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
    if (!contexte.value) return
    await charger().catch(() => {})
    if (!flux || flux.readyState === EventSource.CLOSED) ouvrirFlux()
    void file.vider()
  }

  watch(
    contexte,
    async (nouveau, ancien) => {
      if (nouveau?.prefixe === ancien?.prefixe) return
      fermerFlux()
      workflow.value = null
      jetons.value = {}
      if (nouveau) await chargerReferences().catch(() => {})
    },
    { immediate: true },
  )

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

  file.quandFicheRecue((operation, fiche) => {
    if (fiche && operation.hotel_id === contexte.value?.hotel) fusionner([fiche])
    if (operation.nature === 'incident') {
      versionIncidents.value++
      relireBientot()
    }
  })

  function surveiller() {
    setInterval(() => (horloge.value = Date.now()), 30_000)
    window.addEventListener('online', reprendre)
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') void reprendre()
    })
  }

  // ── Actions de terrain ──
  const scan = shallowRef<{ chambre_id: number; jeton: string; le: number } | null>(null)

  function etapes(statut: StatutMenage): EtapeWorkflow | undefined {
    return workflow.value?.etapes.find((e) => e.statut === statut)
  }

  async function changerStatut({ chambre, fiche }: Ligne, vers: StatutMenage, commentaire = '') {
    const recent = scan.value?.chambre_id === chambre.id && Date.now() - scan.value.le < VALIDITE_SCAN_MS
    try {
      await file.faire(chambre, fiche.jour, {
        nature: 'transition',
        vers,
        depuis: fiche.statut,
        commentaire,
        jeton_pastille: recent ? scan.value!.jeton : null,
      })
    } catch (e) {
      avis.erreur(e)
    }
  }

  return {
    aujourdhui,
    horloge,
    jour,
    choisirJour,
    programme,
    lignes,
    workflow,
    jetons,
    luLe,
    erreur,
    versionIncidents,
    scan,
    etapes,
    charger,
    chargerReferences,
    fusionner,
    surveiller,
    changerStatut,
  }
})
