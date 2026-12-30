<script setup lang="ts">
import { CalendarPlus, ChevronLeft, ChevronRight, ListChecks, X } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { api, messageDe, obtenir } from '../api/client'
import type { StatutFiche } from '../api/types'
import CarteChambre from '../composants/CarteChambre.vue'
import ChoixPersonnes from '../composants/ChoixPersonnes.vue'
import Porte from '../composants/Porte.vue'
import { dateLongue, decaler, duree, estUnJour, jourLisible } from '../domaine/dates'
import { SANS_FICHE, STATUTS } from '../domaine/libelles'
import { avecFiche, minutesPrevues, parEtage, parUrgence, pluriel } from '../domaine/lignes'
import type { Changement } from '../domaine/repartition'
import { useAvis } from '../stores/avis'
import { type Ligne, type LigneAvecFiche, useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

type Filtre = StatutFiche | 'sans_fiche'

const programme = useProgramme()
const session = useSession()
const avis = useAvis()

const menage = computed(() => session.acces?.role === 'femme_de_menage')
const vueListe = ref(menage.value)
// Une même personne peut avoir un autre rôle dans un autre hôtel.
watch(menage, (oui) => (vueListe.value = oui))

// ── Liste de travail ──
const TERMINEES: StatutFiche[] = ['faite', 'verifiee', 'rien_a_faire']
const mesChambres = computed(() => {
  const moi = session.utilisateurId
  return parUrgence(programme.lignes.filter(avecFiche).filter((l) => l.fiche.affectes.some((p) => p.utilisateur_id === moi)), moi)
})
const aSuivre = computed(() => mesChambres.value.filter((l) => !TERMINEES.includes(l.fiche.statut)))
const finies = computed(() => mesChambres.value.filter((l) => TERMINEES.includes(l.fiche.statut)))

// ── Tableau ──
const filtreStatut = ref<Filtre | null>(null)
/** `0` : chambres à confier. Sans rien à y faire, une chambre n'attend personne. */
const filtrePersonne = ref<number | null>(null)
const A_CONFIER = { utilisateur_id: 0, nom: 'Personne' }
const responsables = ({ fiche }: Ligne) =>
  fiche?.affectes.length ? fiche.affectes : fiche && fiche.type !== 'ne_pas_faire' ? [A_CONFIER] : []
const etatDe = (l: Ligne): Filtre => l.fiche?.statut ?? 'sans_fiche'

const deLaPersonne = computed(() =>
  programme.lignes.filter((l) => filtrePersonne.value === null || responsables(l).some((p) => p.utilisateur_id === filtrePersonne.value)),
)
const visibles = computed(() =>
  deLaPersonne.value.filter((l) => filtreStatut.value === null || etatDe(l) === filtreStatut.value),
)
const groupes = computed(() => parEtage(programme.programme?.etages ?? [], visibles.value))
const statuts = computed(() =>
  [...Object.keys(STATUTS), 'sans_fiche'].flatMap((cle) => {
    const filtre = cle as Filtre
    const nombre = deLaPersonne.value.filter((l) => etatDe(l) === filtre).length
    if (!nombre && filtreStatut.value !== filtre) return []
    return [{ filtre, nombre, ...(filtre === 'sans_fiche' ? SANS_FICHE : STATUTS[filtre]) }]
  }),
)
const personnes = computed(() => {
  const groupe = new Map<number, { nom: string; nombre: number; minutes: number }>()
  for (const ligne of programme.lignes.filter(avecFiche)) {
    const personnes = responsables(ligne)
    for (const { utilisateur_id, nom } of personnes) {
      const p = groupe.get(utilisateur_id) ?? { nom, nombre: 0, minutes: 0 }
      p.nombre++
      // À plusieurs, le temps se partage.
      p.minutes += minutesPrevues(ligne.chambre, ligne.fiche) / personnes.length
      groupe.set(utilisateur_id, p)
    }
  }
  return [...groupe].map(([id, p]) => ({ id, ...p })).sort((a, b) => Number(!a.id) - Number(!b.id) || a.nom.localeCompare(b.nom))
})

watch(personnes, (liste) => {
  // Sans cela, le filtre resterait actif alors que son bouton a disparu.
  if (!liste.some((p) => p.id === filtrePersonne.value)) filtrePersonne.value = null
})

// ── Sélection de plusieurs chambres ──
const selection = ref<Set<number> | null>(null)
const enregistrement = ref(false)
watch(() => programme.jour, () => (selection.value = null))

function basculer(id: number) {
  const s = new Set(selection.value)
  if (!s.delete(id)) s.add(id)
  selection.value = s
}
const choisies = computed(() => programme.lignes.filter(avecFiche).filter((l) => selection.value?.has(l.chambre.id)))
const aFaire = (lignes: Ligne[]) => lignes.filter(avecFiche).filter((l) => l.fiche.type !== 'ne_pas_faire')
const dejaConfiees = (lignes: LigneAvecFiche[]) => lignes.map((l) => l.fiche.affectes.map((p) => p.utilisateur_id))

async function confier(lignes: LigneAvecFiche[], changement: Changement) {
  if (enregistrement.value) return
  enregistrement.value = true
  try {
    programme.fusionner(
      await obtenir(
        api.POST('/hotels/{hotel_id}/programmes/{jour}/affectations', {
          params: { path: { hotel_id: session.hotel!.id, jour: programme.jour } },
          body: { chambre_ids: lignes.map((l) => l.chambre.id), ...changement },
        }),
      ),
    )
    if (selection.value) selection.value = new Set()
    avis.montrer(`${pluriel(lignes.length, 'chambre')} : répartition enregistrée`)
  } catch (erreur) {
    avis.montrer(messageDe(erreur), 'erreur')
  } finally {
    enregistrement.value = false
  }
}
</script>

<template>
  <div class="mb-3 flex flex-wrap items-center gap-2">
    <div class="carte flex items-center">
      <button type="button" class="btn-icone" aria-label="Jour précédent" @click="programme.choisirJour(decaler(programme.jour, -1))"><ChevronLeft /></button>
      <label class="relative px-1 text-center has-focus-visible:outline-3 has-focus-visible:outline-focus">
        <h1 class="min-w-28 text-lg leading-tight font-semibold first-letter:uppercase">{{ jourLisible(programme.jour, programme.aujourdhui) }}</h1>
        <span class="block text-xs text-discret">{{ dateLongue(programme.jour) }}</span>
        <input
          type="date"
          class="absolute inset-0 size-full opacity-0"
          aria-label="Choisir un jour"
          :value="programme.jour"
          @click="($event.target as HTMLInputElement).showPicker?.()"
          @change="estUnJour(($event.target as HTMLInputElement).value) && programme.choisirJour(($event.target as HTMLInputElement).value)"
        />
      </label>
      <button type="button" class="btn-icone" aria-label="Jour suivant" @click="programme.choisirJour(decaler(programme.jour, 1))"><ChevronRight /></button>
    </div>
    <button v-if="programme.jour !== programme.aujourdhui" type="button" class="btn" @click="programme.choisirJour(programme.aujourdhui)">Aujourd'hui</button>
    <button
      v-if="session.peut('fiches.affecter') && !vueListe && programme.programme?.fiches.length"
      type="button"
      class="btn ml-auto"
      :aria-pressed="!!selection"
      @click="selection = selection ? null : new Set()"
    >
      <component :is="selection ? X : ListChecks" :size="20" />{{ selection ? 'Terminer' : 'Répartir' }}
    </button>
  </div>

  <div v-if="menage" class="mb-4 grid grid-cols-2 gap-2">
    <button type="button" class="puce justify-center" :aria-pressed="vueListe" @click="vueListe = true">Mes chambres</button>
    <button type="button" class="puce justify-center" :aria-pressed="!vueListe" @click="vueListe = false">Tout l'hôtel</button>
  </div>

  <p v-if="!programme.programme" class="py-16 text-center text-discret">
    {{ programme.erreur || 'Chargement du programme…' }}
  </p>

  <div v-else-if="!programme.lignes.length" class="carte p-8 text-center">
    <p class="font-semibold">Aucune chambre pour l'instant.</p>
    <RouterLink v-if="session.peut('structure.gerer')" to="/reglages/chambres" class="btn btn-principal mt-4">Créer les étages et les chambres</RouterLink>
  </div>

  <template v-else-if="vueListe">
    <p v-if="!mesChambres.length" class="carte p-8 text-center">
      <span class="block font-semibold">Aucune chambre ne vous est confiée ce jour-là.</span>
      <span class="mt-1 block text-discret">Elles apparaîtront ici dès qu'elles seront réparties.</span>
    </p>
    <template v-else>
      <p class="mb-3 font-medium" role="status">
        {{ aSuivre.length ? `${aSuivre.length} à faire sur ${mesChambres.length}` : 'Toutes vos chambres sont terminées.' }}
      </p>
      <div class="grid gap-3 md:grid-cols-2"><CarteChambre v-for="l in aSuivre" :key="l.chambre.id" :ligne="l" /></div>
      <template v-if="finies.length">
        <h2 class="mt-6 mb-2 font-semibold">Terminées</h2>
        <div class="grid gap-3 md:grid-cols-2"><CarteChambre v-for="l in finies" :key="l.chambre.id" :ligne="l" /></div>
      </template>
    </template>
  </template>

  <template v-else>
    <div v-if="!programme.programme.fiches.length" class="carte mb-4 flex flex-wrap items-center gap-3 p-4">
      <p class="flex-1 font-semibold">Rien n'est encore préparé pour {{ dateLongue(programme.jour) }}.</p>
      <RouterLink v-if="session.peut('fiches.gerer')" :to="{ path: '/preparer', query: { jour: programme.jour } }" class="btn btn-principal"><CalendarPlus :size="20" />Préparer</RouterLink>
    </div>
    <div v-else class="-mx-4 mb-2 flex gap-2 overflow-x-auto px-4 pb-1" role="group" aria-label="Filtrer par statut">
      <button
        v-for="s in statuts"
        :key="s.filtre"
        type="button"
        class="puce"
        :aria-pressed="filtreStatut === s.filtre"
        @click="filtreStatut = filtreStatut === s.filtre ? null : s.filtre"
      >
        <component :is="s.icone" :size="17" aria-hidden="true" />{{ s.nom }} <strong>{{ s.nombre }}</strong>
      </button>
    </div>
    <div v-if="personnes.length > 1" class="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1" role="group" aria-label="Filtrer par personne">
      <button
        v-for="p in personnes"
        :key="p.id"
        type="button"
        class="puce"
        :aria-pressed="filtrePersonne === p.id"
        @click="filtrePersonne = filtrePersonne === p.id ? null : p.id"
      >
        {{ p.nom }} <strong>{{ p.nombre }}</strong>
        <span v-if="p.minutes" class="text-sm opacity-75">{{ duree(Math.round(p.minutes)) }}</span>
      </button>
    </div>

    <p v-if="!visibles.length" class="py-10 text-center text-discret">Aucune chambre ne correspond à ces filtres.</p>
    <section v-for="g in groupes" :key="g.etage.id" class="mb-6">
      <div class="mb-2 flex items-center gap-3">
        <h2 class="font-semibold">{{ g.etage.libelle }}</h2>
        <ChoixPersonnes
          v-if="selection && aFaire(g.lignes).length"
          class="btn min-h-10 py-1.5 text-sm"
          :titre="`Confier à, ${g.etage.libelle} (${pluriel(aFaire(g.lignes).length, 'chambre')})`"
          :personnes="programme.programme.affectables"
          :chambres="dejaConfiees(aFaire(g.lignes))"
          :disabled="enregistrement"
          confirmer="Confier"
          @change="(c) => confier(aFaire(g.lignes), c)"
        >
          Confier l'étage à
        </ChoixPersonnes>
      </div>
      <div class="grid grid-cols-[repeat(auto-fill,minmax(9.5rem,1fr))] gap-3">
        <template v-for="l in g.lignes" :key="l.chambre.id">
          <button v-if="selection" type="button" class="rounded-xl disabled:opacity-50" :disabled="!l.fiche" :aria-pressed="selection.has(l.chambre.id)" @click="basculer(l.chambre.id)">
            <Porte :ligne="l" :choisie="selection.has(l.chambre.id)" />
          </button>
          <RouterLink v-else :to="`/chambres/${l.chambre.id}`" class="rounded-xl"><Porte :ligne="l" /></RouterLink>
        </template>
      </div>
    </section>
  </template>

  <div v-if="selection" class="h-28" />
  <div v-if="selection" class="fixed inset-x-0 bottom-[calc(3.9rem+env(safe-area-inset-bottom))] z-20 border-t border-trait bg-white p-3 shadow-[0_-4px_12px_rgb(23_41_77/0.1)] md:bottom-0">
    <div class="mx-auto flex max-w-6xl flex-wrap items-center gap-2">
      <span class="min-w-0 flex-1 font-semibold" role="status">
        {{ choisies.length ? pluriel(choisies.length, 'chambre') : 'Confiez un étage, ou touchez des chambres' }}
      </span>
      <ChoixPersonnes
        v-if="choisies.length"
        class="btn btn-principal min-w-40"
        :titre="`Confier à (${pluriel(choisies.length, 'chambre')})`"
        :personnes="programme.programme?.affectables ?? []"
        :chambres="dejaConfiees(choisies)"
        :disabled="enregistrement"
        confirmer="Confier"
        @change="(c) => confier(choisies, c)"
      >
        Confier à
      </ChoixPersonnes>
    </div>
  </div>
</template>
