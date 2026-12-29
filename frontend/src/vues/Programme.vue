<script setup lang="ts">
import { ChevronLeft, ChevronRight, ListChecks, X } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { api, messageDe, obtenir } from '../api/client'
import type { CategorieMenage, Etage, StatutMenage } from '../api/types'
import BoutonNfc from '../composants/BoutonNfc.vue'
import CarteChambre from '../composants/CarteChambre.vue'
import Porte from '../composants/Porte.vue'
import { dateLongue, decaler, duree, jourLisible } from '../domaine/dates'
import { CATEGORIES, HORS_SERVICE, STATUTS } from '../domaine/libelles'
import { minutesPrevues, parEtage, parPriorite } from '../domaine/lignes'
import { useAvis } from '../stores/avis'
import { type Ligne, useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

type Filtre = StatutMenage | 'hors_service'

const programme = useProgramme()
const session = useSession()
const avis = useAvis()

const encadre = computed(() => session.peut('programme.gerer'))
const menage = computed(() => session.acces?.role === 'femme_de_menage')
const vueListe = ref(menage.value)
// Une même personne peut avoir un autre rôle dans un autre hôtel.
watch(menage, (oui) => (vueListe.value = oui))

// ── Liste de travail ──
const mesChambres = computed(() =>
  parPriorite(programme.lignes.filter((l) => l.fiche.affectee_a?.utilisateur_id === session.utilisateurId)),
)
const aSuivre = computed(() => mesChambres.value.filter((l) => !['a_controler', 'prete'].includes(l.fiche.statut)))
const finies = computed(() => mesChambres.value.filter((l) => ['a_controler', 'prete'].includes(l.fiche.statut)))

// ── Tableau ──
const filtreStatut = ref<Filtre | null>(null)
/** `0` : chambres confiées à personne. */
const filtrePersonne = ref<number | null>(null)
const etatDe = (l: Ligne): Filtre => (l.chambre.hors_service ? 'hors_service' : l.fiche.statut)

const deLaPersonne = computed(() =>
  programme.lignes.filter(
    (l) => filtrePersonne.value === null || (l.fiche.affectee_a?.utilisateur_id ?? 0) === filtrePersonne.value,
  ),
)
const visibles = computed(() =>
  deLaPersonne.value.filter((l) => filtreStatut.value === null || etatDe(l) === filtreStatut.value),
)
const groupes = computed(() => parEtage(programme.programme?.etages ?? [], visibles.value))
const statuts = computed(() =>
  [...Object.keys(STATUTS), 'hors_service'].flatMap((cle) => {
    const filtre = cle as Filtre
    const nombre = deLaPersonne.value.filter((l) => etatDe(l) === filtre).length
    if (!nombre && filtreStatut.value !== filtre) return []
    return [{ filtre, nombre, ...(filtre === 'hors_service' ? HORS_SERVICE : STATUTS[filtre]) }]
  }),
)
const personnes = computed(() => {
  const groupe = new Map<number, { nom: string; nombre: number; minutes: number }>()
  for (const { chambre, fiche } of programme.lignes) {
    const id = fiche.affectee_a?.utilisateur_id ?? 0
    const p = groupe.get(id) ?? { nom: fiche.affectee_a?.nom ?? 'Personne', nombre: 0, minutes: 0 }
    p.nombre++
    p.minutes += minutesPrevues(chambre, fiche)
    groupe.set(id, p)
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
function basculerEtage(etage: Etage) {
  const ids = visibles.value.filter((l) => l.chambre.etage_id === etage.id).map((l) => l.chambre.id)
  const s = new Set(selection.value)
  const complet = ids.every((id) => s.has(id))
  for (const id of ids) complet ? s.delete(id) : s.add(id)
  selection.value = s
}
async function enregistrer(action: (ids: number[]) => Promise<void>) {
  if (!selection.value?.size || enregistrement.value) return
  enregistrement.value = true
  try {
    await action([...selection.value])
    selection.value = null
  } catch (erreur) {
    avis.montrer(messageDe(erreur), 'erreur')
  } finally {
    enregistrement.value = false
  }
}
const chemin = () => ({ hotel_id: session.hotel!.id, jour: programme.jour })

function affecter(evenement: Event) {
  const champ = evenement.target as HTMLSelectElement
  const affectee_a_id = Number(champ.value) || null
  champ.value = ''
  void enregistrer(async (chambre_ids) => {
    programme.fusionner(
      await obtenir(
        api.POST('/hotels/{hotel_id}/programmes/{jour}/affectations', {
          params: { path: chemin() },
          body: { chambre_ids, affectee_a_id },
        }),
      ),
    )
  })
}
function categoriser(evenement: Event) {
  const champ = evenement.target as HTMLSelectElement
  const categorie = champ.value as CategorieMenage
  champ.value = ''
  void enregistrer(async (ids) => {
    for (const chambre_id of ids) {
      programme.fusionner([
        await obtenir(
          api.PATCH('/hotels/{hotel_id}/programmes/{jour}/fiches/{chambre_id}', {
            params: { path: { ...chemin(), chambre_id } },
            body: { categorie },
          }),
        ),
      ])
    }
  })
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
          @change="programme.choisirJour(($event.target as HTMLInputElement).value || programme.aujourdhui)"
        />
      </label>
      <button type="button" class="btn-icone" aria-label="Jour suivant" @click="programme.choisirJour(decaler(programme.jour, 1))"><ChevronRight /></button>
    </div>
    <button v-if="programme.jour !== programme.aujourdhui" type="button" class="btn" @click="programme.choisirJour(programme.aujourdhui)">Aujourd'hui</button>
    <div class="ml-auto flex gap-2">
      <BoutonNfc />
      <button v-if="encadre && !vueListe" type="button" class="btn" :aria-pressed="!!selection" @click="selection = selection ? null : new Set()">
        <component :is="selection ? X : ListChecks" :size="20" />{{ selection ? 'Terminer' : 'Répartir' }}
      </button>
    </div>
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
    <div class="-mx-4 mb-2 flex gap-2 overflow-x-auto px-4 pb-1" role="group" aria-label="Filtrer par statut">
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
        <span v-if="p.minutes" class="text-sm opacity-75">{{ duree(p.minutes) }}</span>
      </button>
    </div>

    <p v-if="!visibles.length" class="py-10 text-center text-discret">Aucune chambre ne correspond à ces filtres.</p>
    <section v-for="g in groupes" :key="g.etage.id" class="mb-6">
      <h2 class="mb-2 flex items-center gap-3 font-semibold">
        {{ g.etage.libelle }}
        <button v-if="selection" type="button" class="btn min-h-9 py-1 text-sm" @click="basculerEtage(g.etage)">Tout l'étage</button>
      </h2>
      <div class="grid grid-cols-[repeat(auto-fill,minmax(9.5rem,1fr))] gap-3">
        <template v-for="l in g.lignes" :key="l.chambre.id">
          <button v-if="selection" type="button" class="rounded-xl" :aria-pressed="selection.has(l.chambre.id)" @click="basculer(l.chambre.id)">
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
      <span class="basis-full font-semibold sm:basis-auto sm:pr-4" role="status">
        {{ selection.size ? `${selection.size} chambre${selection.size > 1 ? 's' : ''}` : 'Touchez les chambres à répartir' }}
      </span>
      <select class="saisie flex-1" aria-label="Confier à" :disabled="!selection.size || enregistrement" @change="affecter">
        <option value="" selected hidden>Confier à…</option>
        <option v-for="a in programme.programme?.affectables" :key="a.utilisateur_id" :value="a.utilisateur_id">{{ a.nom }}</option>
        <option value="0">Personne</option>
      </select>
      <select v-if="!session.hotel?.programme_pilote" class="saisie flex-1" aria-label="Type de ménage" :disabled="!selection.size || enregistrement" @change="categoriser">
        <option value="" selected hidden>Type de ménage…</option>
        <option v-for="(nom, cle) in CATEGORIES" :key="cle" :value="cle">{{ nom }}</option>
      </select>
    </div>
  </div>
</template>
