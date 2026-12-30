<script setup lang="ts">
/** Dire, d'un seul écran, ce qu'il y aura à faire dans chaque chambre : le plus souvent la veille. */
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { api, messageDe, obtenir } from '../api/client'
import type { Programme } from '../api/types'
import ChampsFiche from '../composants/ChampsFiche.vue'
import ChoixPersonnes from '../composants/ChoixPersonnes.vue'
import { demander } from '../composants/confirmation'
import { dateLongue, decaler, estUnJour, jourAPreparer } from '../domaine/dates'
import { STATUTS } from '../domaine/libelles'
import { parEtage, pluriel } from '../domaine/lignes'
import { type Saisie, preparation, saisieDe } from '../domaine/preparation'
import { type Changement, appliquer } from '../domaine/repartition'
import { useAvis } from '../stores/avis'
import { useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

const session = useSession()
const programme = useProgramme()
const avis = useAvis()
const route = useRoute()
const routeur = useRouter()

// ── Le jour préparé ──
// Écrit dans l'adresse dès l'ouverture : ni minuit ni un rechargement de la page ne le changent.
const jour = computed(() => (estUnJour(route.query.jour) ? route.query.jour : null))
watch(
  () => route.fullPath,
  () => {
    if (route.path === '/preparer' && !jour.value) choisirJour(jourAPreparer(session.fuseau, session.heurePlanification))
  },
  { immediate: true },
)
function choisirJour(voulu: string) {
  void routeur.replace({ path: '/preparer', query: { jour: voulu } })
}

function autreDate(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const voulu = champ.value
  if (!estUnJour(voulu)) return
  // Si la personne renonce à partir, elle doit pouvoir choisir de nouveau cette même date.
  champ.value = jour.value ?? ''
  choisirJour(voulu)
}

const demain = computed(() => decaler(programme.aujourdhui, 1))
const quand = computed(() => {
  if (jour.value === programme.aujourdhui) return { nom: "Aujourd'hui", couleur: 'bg-en-cours' }
  if (jour.value === demain.value) return { nom: 'Demain', couleur: 'bg-demain' }
  const passe = jour.value !== null && jour.value < programme.aujourdhui
  return { nom: passe ? 'Jour passé' : 'Autre jour', couleur: 'bg-ne-pas-deranger' }
})

// ── Les chambres ──
const recu = shallowRef<Programme | null>(null)
const avant = shallowRef(new Map<number, Saisie>())
const saisies = ref(new Map<number, Saisie>())
const erreur = ref('')

function recevoir(p: Programme) {
  const fiches = new Map(p.fiches.map((f) => [f.chambre_id, f]))
  recu.value = p
  avant.value = new Map(p.chambres.map((c) => [c.id, saisieDe(fiches.get(c.id))]))
  saisies.value = new Map(p.chambres.map((c) => [c.id, saisieDe(fiches.get(c.id))]))
}
const groupes = computed(() => {
  if (!recu.value) return []
  const fiches = new Map(recu.value.fiches.map((f) => [f.chambre_id, f]))
  const lignes = recu.value.chambres.map((chambre) => ({ chambre, fiche: fiches.get(chambre.id) ?? null }))
  return parEtage(recu.value.etages, lignes)
})
const affectables = computed(() => (session.peut('fiches.affecter') ? recu.value?.affectables : undefined))
const prevues = computed(() => [...saisies.value.values()].filter((s) => s.type).length)

// ── Confier un étage ──
/** Une chambre encore vide reçoit aussi ces personnes : elles y seront si on lui choisit un type ensuite. */
const aConfier = (lignes: { chambre: { id: number } }[]) =>
  lignes.map((l) => saisies.value.get(l.chambre.id)!).filter((s) => s.type !== 'ne_pas_faire')
/** Les cases montrent les chambres à faire, ou tout l'étage tant que rien n'y est choisi. */
function dejaConfiees(lignes: { chambre: { id: number } }[]) {
  const etage = aConfier(lignes)
  const prevues = etage.filter((s) => s.type)
  return (prevues.length ? prevues : etage).map((s) => s.affecte_ids)
}
function confierEtage(lignes: { chambre: { id: number } }[], changement: Changement) {
  for (const saisie of aConfier(lignes)) saisie.affecte_ids = appliquer(saisie.affecte_ids, changement)
}

async function charger() {
  const hotel_id = session.hotel?.id
  const voulu = jour.value
  recu.value = null
  erreur.value = ''
  if (!hotel_id || !voulu) return
  try {
    const p = await obtenir(api.GET('/hotels/{hotel_id}/programmes/{jour}', { params: { path: { hotel_id, jour: voulu } } }))
    if (voulu === jour.value && hotel_id === session.hotel?.id) recevoir(p)
  } catch (e) {
    if (voulu === jour.value) erreur.value = messageDe(e)
  }
}
watch([jour, () => session.hotel?.id], charger, { immediate: true })

// ── Enregistrer ──
const aEnvoyer = computed(() => preparation(avant.value, saisies.value))
const changements = computed(() => (recu.value ? aEnvoyer.value.fiches.length + aEnvoyer.value.supprimer.length : 0))
const enCours = ref(false)

async function enregistrer() {
  if (!recu.value || !changements.value || enCours.value) return
  enCours.value = true
  erreur.value = ''
  const { hotel_id, jour } = recu.value
  try {
    recevoir(
      await obtenir(
        api.PATCH('/hotels/{hotel_id}/programmes/{jour}', { params: { path: { hotel_id, jour } }, body: aEnvoyer.value }),
      ),
    )
    avis.montrer(`Enregistré pour ${dateLongue(jour)}`)
  } catch (e) {
    erreur.value = messageDe(e)
  } finally {
    enCours.value = false
  }
}

// ── Ne rien perdre en partant ──
async function peutPartir() {
  // Session expirée : la page de connexion ne doit pas attendre une réponse.
  if (!changements.value || !session.compte) return true
  const reponse = await demander({
    titre: 'Quitter sans enregistrer ?',
    texte: `${pluriel(changements.value, 'chambre')} pour ${dateLongue(recu.value!.jour)}, pas encore enregistrée${changements.value > 1 ? 's' : ''}.`,
    oui: 'Ne pas enregistrer',
    danger: true,
  })
  return reponse !== null
}
onBeforeRouteLeave(peutPartir)
onBeforeRouteUpdate(peutPartir)
function retenirOnglet(evenement: BeforeUnloadEvent) {
  if (changements.value) evenement.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', retenirOnglet))
onBeforeUnmount(() => window.removeEventListener('beforeunload', retenirOnglet))
</script>

<template>
  <section
    v-if="jour"
    class="sticky top-[calc(3.5rem+env(safe-area-inset-top))] z-20 -mx-4 -mt-4 mb-4 px-4 pt-2.5 pb-3 text-white shadow-md sm:rounded-b-xl"
    :class="quand.couleur"
  >
    <h1 class="leading-tight">
      <span class="block text-sm font-semibold">Préparer · {{ quand.nom }}</span>
      <span class="block font-porte text-[2rem] leading-none font-semibold first-letter:uppercase">{{ dateLongue(jour) }}</span>
    </h1>
    <div class="mt-2 flex flex-wrap gap-2">
      <button type="button" class="puce text-marine" :aria-pressed="jour === programme.aujourdhui" @click="choisirJour(programme.aujourdhui)">Aujourd'hui</button>
      <button type="button" class="puce text-marine" :aria-pressed="jour === demain" @click="choisirJour(demain)">Demain</button>
      <label class="puce relative text-marine has-focus-visible:outline-3 has-focus-visible:outline-white" :aria-pressed="jour !== demain && jour !== programme.aujourdhui">
        Autre date
        <input
          type="date"
          class="absolute inset-0 size-full opacity-0"
          aria-label="Autre date"
          :value="jour"
          @click="($event.target as HTMLInputElement).showPicker?.()"
          @change="autreDate"
        />
      </label>
    </div>
  </section>

  <div v-if="!recu" class="py-16 text-center text-discret">
    <p>{{ erreur || 'Chargement…' }}</p>
    <button v-if="erreur" type="button" class="btn mt-4" @click="charger">Réessayer</button>
  </div>
  <div v-else-if="!recu.chambres.length" class="carte p-8 text-center font-semibold">Aucune chambre pour l'instant.</div>

  <template v-else>
    <p class="mb-3 text-discret">
      Touchez ce qu'il y a à faire dans chaque chambre. Laissez vide quand il n'y a rien.
      <strong class="font-semibold text-encre">{{ pluriel(prevues, 'chambre') }} sur {{ recu.chambres.length }}.</strong>
    </p>
    <section v-for="g in groupes" :key="g.etage.id" class="mb-6">
      <div class="mb-2 flex min-h-10 items-center justify-between gap-3">
        <h2 class="font-semibold">{{ g.etage.libelle }}</h2>
        <ChoixPersonnes
          v-if="affectables && aConfier(g.lignes).length"
          class="btn min-h-10 py-1.5 text-sm"
          :titre="`Confier à, ${g.etage.libelle}`"
          :personnes="affectables"
          :chambres="dejaConfiees(g.lignes)"
          @change="(c) => confierEtage(g.lignes, c)"
        >
          Confier l'étage à
        </ChoixPersonnes>
      </div>
      <ul class="carte divide-y divide-trait">
        <li
          v-for="l in g.lignes"
          :key="l.chambre.id"
          class="flex gap-2.5 px-3 py-3 sm:gap-5 sm:px-4"
          :class="!saisies.get(l.chambre.id)?.type && 'bg-neutre-clair/40'"
        >
          <span class="w-11 shrink-0 sm:w-14">
            <span class="block font-porte text-3xl leading-10 font-semibold" :class="!saisies.get(l.chambre.id)?.type && 'text-discret'">{{ l.chambre.nom }}</span>
            <span v-if="l.fiche && !['a_faire', 'rien_a_faire'].includes(l.fiche.statut)" class="block text-xs leading-tight font-semibold">{{ STATUTS[l.fiche.statut].nom }}</span>
          </span>
          <ChampsFiche
            v-if="saisies.has(l.chambre.id)"
            :model-value="saisies.get(l.chambre.id)!"
            class="min-w-0 flex-1"
            :chambre="l.chambre.nom"
            :fiche="l.fiche"
            :affectables
          />
        </li>
      </ul>
    </section>
    <div class="h-24" />
    <div class="fixed inset-x-0 bottom-[calc(3.9rem+env(safe-area-inset-bottom))] z-20 border-t border-trait bg-white p-3 shadow-[0_-4px_12px_rgb(23_41_77/0.1)] md:bottom-0">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2">
        <p v-if="erreur" role="alert" class="basis-full font-medium text-alerte">{{ erreur }}</p>
        <span class="hidden flex-1 text-discret sm:block" role="status">
          {{ changements ? `${pluriel(changements, 'chambre')} à enregistrer` : 'Tout est enregistré' }}
        </span>
        <button type="button" class="btn btn-principal min-h-12 w-full sm:w-auto" :disabled="!changements || enCours" @click="enregistrer">
          Enregistrer pour {{ dateLongue(recu.jour) }}<template v-if="changements"> ({{ changements }})</template>
        </button>
      </div>
    </div>
  </template>
</template>
