import { defineStore } from 'pinia'
import { computed, ref, shallowRef, watch } from 'vue'
import { ErreurReseau, api, obtenir, quandRefus } from '../api/client'
import type { Compte, Permission, TypePointage } from '../api/types'
import { estPresent } from '../domaine/pointage'
import { baseBloquee, ecrireCache, lireCache, purgerCache } from '../hors-ligne/base'
import { horloge } from './horloge'

const CLE_HOTEL = 'mg.hotel'
const CLE_DERNIER = 'mg.dernier-utilisateur'

function nomAppareil(): string {
  const ua = navigator.userAgent
  const systeme = /Android|iPhone|iPad|Windows|Mac OS|Linux/.exec(ua)?.[0] ?? 'Appareil inconnu'
  const navigateur = /Edg|Firefox|Chrome|Safari/.exec(ua)?.[0] ?? 'Navigateur'
  return `${navigateur === 'Edg' ? 'Edge' : navigateur} · ${systeme === 'Mac OS' ? 'Mac' : systeme}`
}

export const useSession = defineStore('session', () => {
  const compte = shallowRef<Compte | null>(null)
  const hotelChoisi = ref(Number(localStorage.getItem(CLE_HOTEL)) || 0)

  const utilisateurId = computed(() => compte.value?.utilisateur_id ?? null)
  const acces = computed(
    () => compte.value?.hotels.find((h) => h.hotel.id === hotelChoisi.value) ?? compte.value?.hotels[0] ?? null,
  )
  const hotel = computed(() => acces.value?.hotel ?? null)
  const fuseau = computed(() => hotel.value?.fuseau_horaire ?? 'Europe/Paris')
  // Absente aussi d'un compte gardé sur le téléphone avant que ce réglage existe.
  const heurePlanification = computed(() => hotel.value?.heure_planification ?? '18:00')

  /** Le rôle pointe et la personne n'est pas arrivée, ou est repartie : seul le pointage lui est ouvert. */
  const doitPointer = computed(
    () => !!acces.value?.pointage_requis && !estPresent(acces.value.dernier_pointage, fuseau.value, horloge.value),
  )

  function peut(permission: Permission): boolean {
    return acces.value?.permissions.includes(permission) ?? false
  }
  function choisirHotel(id: number) {
    hotelChoisi.value = id
    localStorage.setItem(CLE_HOTEL, String(id))
  }

  function retenir(nouveau: Compte | null) {
    // Un même compte relu ne doit pas relancer tout ce qui en dépend.
    if (JSON.stringify(nouveau) !== JSON.stringify(compte.value)) compte.value = nouveau
    // L'hôtel affiché devient un choix : être ajouté à un autre hôtel ne doit pas y envoyer la personne.
    if (hotel.value && hotel.value.id !== hotelChoisi.value) choisirHotel(hotel.value.id)
    if (nouveau) void ecrireCache('compte', nouveau)
    else void purgerCache((cle) => cle === 'compte')
  }

  // Le compte n'a pas pu être gardé pendant le blocage : sans lui, pas de démarrage hors ligne.
  watch(baseBloquee, (bloquee) => {
    if (!bloquee && compte.value) void ecrireCache('compte', compte.value)
  })

  async function actualiser() {
    retenir(await obtenir(api.GET('/moi')))
  }

  /** Reprend la session du téléphone. Hors ligne, le dernier compte connu suffit pour travailler. */
  async function demarrer() {
    quandRefus('non_authentifie', () => retenir(null))
    // Parti depuis un autre appareil, ou rôle qui vient de passer au pointage.
    quandRefus('pointage_requis', () => void actualiser().catch(() => {}))
    compte.value = (await lireCache<Compte>('compte')) ?? null
    const relecture = actualiser().catch((erreur) => {
      if (erreur instanceof ErreurReseau) console.info('Démarrage hors ligne')
    })
    if (!compte.value) await relecture
  }

  async function connecter(identifiant: string, motDePasse: string) {
    const { compte: nouveau } = await obtenir(
      api.POST('/sessions', {
        body: { identifiant, mot_de_passe: motDePasse, mode: 'cookie', appareil: nomAppareil() },
      }),
    )
    // Les données gardées sur un téléphone partagé ne passent pas d'une personne à l'autre.
    if (localStorage.getItem(CLE_DERNIER) !== String(nouveau.utilisateur_id)) await purgerCache()
    localStorage.setItem(CLE_DERNIER, String(nouveau.utilisateur_id))
    retenir(nouveau)
    void navigator.storage?.persist?.()
  }

  /** Demande le réseau : l'heure qui compte est celle du serveur. */
  async function pointer(type: TypePointage) {
    await obtenir(
      api.POST('/hotels/{hotel_id}/pointages', { params: { path: { hotel_id: hotel.value!.id } }, body: { type } }),
    )
    horloge.value = Date.now()
    await actualiser()
  }

  /** Demande le réseau : seul le serveur peut fermer la session et effacer son cookie. */
  async function deconnecter() {
    await obtenir(api.DELETE('/sessions/courante'))
    await purgerCache()
    retenir(null)
  }

  return {
    compte,
    utilisateurId,
    acces,
    hotel,
    fuseau,
    heurePlanification,
    doitPointer,
    peut,
    choisirHotel,
    retenir,
    actualiser,
    demarrer,
    connecter,
    pointer,
    deconnecter,
  }
})
