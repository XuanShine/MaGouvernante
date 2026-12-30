<script setup lang="ts">
import { ArrowLeft, CheckCheck, Clock, Pencil, Plus, RotateCcw, Sparkles } from 'lucide-vue-next'
import { computed, ref, shallowRef, watch } from 'vue'
import { api, messageDe, obtenir } from '../api/client'
import type { LigneHistorique, Signalement } from '../api/types'
import ActionsChambre from '../composants/ActionsChambre.vue'
import Bascule from '../composants/Bascule.vue'
import DetailSignalement from '../composants/DetailSignalement.vue'
import FormulaireFiche from '../composants/FormulaireFiche.vue'
import FormulaireSignalement from '../composants/FormulaireSignalement.vue'
import LigneSignalement from '../composants/LigneSignalement.vue'
import { duree, heure, jourLisible, moment } from '../domaine/dates'
import { TYPES, apparenceDe, passage, raconter } from '../domaine/libelles'
import { avecFiche, minutesPrevues } from '../domaine/lignes'
import { enumerer } from '../domaine/repartition'
import { useAvis } from '../stores/avis'
import { useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

const props = defineProps<{ id: number }>()
const session = useSession()
const programme = useProgramme()
const avis = useAvis()

const ligne = computed(() => programme.lignes.find((l) => l.chambre.id === props.id))
const prevue = computed(() => (ligne.value && avecFiche(ligne.value) ? ligne.value : null))
const apparence = computed(() => apparenceDe(ligne.value?.fiche ?? null))
const minutes = computed(() => (prevue.value ? minutesPrevues(prevue.value.chambre, prevue.value.fiche) : 0))
const heures = (debut: string, fin: string | null) =>
  `${heure(debut, session.fuseau)} – ${fin ? heure(fin, session.fuseau) : 'en cours'}`

/** Ménages et vérifications mêlés, dans l'ordre où ils ont eu lieu. */
const passages = computed(() => {
  const { menages = [], verifications = [] } = prevue.value?.fiche ?? {}
  return [
    ...menages.map((m) => ({ cle: `m${m.id}`, le: m.debut, icone: Sparkles, qui: m.auteur?.nom, quoi: heures(m.debut, m.fin), note: '' })),
    ...verifications.map((v) => ({
      cle: `v${v.id}`,
      le: v.cree_le,
      icone: v.pret ? CheckCheck : RotateCcw,
      qui: v.auteur?.nom,
      quoi: `${v.pret ? 'prête' : 'à refaire'}, ${heure(v.cree_le, session.fuseau)}`,
      note: v.note,
    })),
  ].sort((a, b) => Date.parse(a.le) - Date.parse(b.le))
})

// ── Historique : lu en ligne ──
const historique = shallowRef<LigneHistorique[]>([])
const suivant = ref<number | null>(null)
const erreurHistorique = ref('')

async function lireHistorique(avant?: number) {
  if (!session.hotel) return
  const path = { hotel_id: session.hotel.id, chambre_id: props.id }
  const query = avant ? { avant } : { limite: 15 }
  try {
    const page = await obtenir(api.GET('/hotels/{hotel_id}/chambres/{chambre_id}/historique', { params: { path, query } }))
    if (path.chambre_id !== props.id) return
    historique.value = avant ? [...historique.value, ...page.elements] : page.elements
    suivant.value = page.suivant
    erreurHistorique.value = ''
  } catch (e) {
    if (avant) avis.erreur(e)
    else erreurHistorique.value = messageDe(e)
  }
}
// Le programme est relu à chaque changement de l'hôtel : c'est aussi le bon moment pour l'historique.
watch([() => props.id, () => session.hotel?.id, () => programme.luLe], () => lireHistorique(), { immediate: true })

const edition = ref(false)
const signaler = ref(false)
const signalementOuvert = shallowRef<Signalement | null>(null)
// Une note ajoutée par quelqu'un d'autre s'affiche aussi dans la fenêtre ouverte.
watch(
  () => ligne.value?.signalements,
  (nouveaux) => (signalementOuvert.value = nouveaux?.find((s) => s.id === signalementOuvert.value?.id) ?? signalementOuvert.value),
)
</script>

<template>
  <div class="mb-3 flex items-center gap-2">
    <RouterLink to="/" class="btn-icone -ml-2" aria-label="Retour au programme"><ArrowLeft /></RouterLink>
    <span class="flex-1 text-discret first-letter:uppercase">{{ jourLisible(programme.jour, programme.aujourdhui) }}</span>
    <button v-if="prevue && session.peut('fiches.gerer')" type="button" class="btn" @click="edition = true"><Pencil :size="18" />Fiche</button>
  </div>

  <p v-if="!ligne" class="py-16 text-center text-discret">
    {{ programme.programme ? "Cette chambre n'est plus dans cet hôtel." : programme.erreur || 'Chargement…' }}
  </p>

  <div v-else class="grid gap-4 lg:grid-cols-2 lg:items-start">
    <div class="min-w-0 space-y-4">
      <section class="carte overflow-hidden">
        <div class="relative border-b border-trait px-5 pt-5 pb-4" :class="apparence.plein">
          <span class="absolute top-4 right-5 size-7 oeillet" aria-hidden="true" />
          <h1 class="font-porte text-7xl leading-none font-semibold"><span class="sr-only">Chambre </span>{{ ligne.chambre.nom }}</h1>
          <p class="mt-2 flex items-center gap-2 text-lg font-semibold" role="status">
            <component :is="apparence.icone" :size="22" aria-hidden="true" />{{ apparence.nom }}
          </p>
        </div>

        <div v-if="prevue" class="space-y-4 p-5">
          <div>
            <p class="flex flex-wrap items-baseline gap-x-3 text-lg">
              <strong class="font-semibold">{{ TYPES[prevue.fiche.type].nom }}</strong>
              <span v-if="passage(prevue.fiche)">{{ passage(prevue.fiche) }}</span>
            </p>
            <p class="flex flex-wrap items-center gap-x-2 text-discret">
              Confiée à {{ enumerer(prevue.fiche.affectes.map((p) => p.nom)) || 'personne' }}
              <span v-if="minutes" class="flex items-center gap-1"><Clock :size="16" aria-hidden="true" />prévu {{ duree(minutes) }}</span>
            </p>
          </div>
          <p v-if="prevue.fiche.note" class="rounded-lg bg-en-cours-clair p-3 font-medium break-words whitespace-pre-line">{{ prevue.fiche.note }}</p>
          <ul v-if="passages.length" class="space-y-1.5" aria-label="Ménages et vérifications">
            <li v-for="p in passages" :key="p.cle" class="flex gap-2">
              <component :is="p.icone" :size="18" class="mt-0.5 shrink-0 text-discret" aria-hidden="true" />
              <span class="min-w-0">
                <span class="font-medium">{{ p.qui ?? 'Compte supprimé' }}</span> · {{ p.quoi }}
                <span v-if="p.note" class="block font-medium break-words">« {{ p.note }} »</span>
              </span>
            </li>
          </ul>
          <div v-if="programme.jourOuvert && session.peut('fiches.cocher')" class="border-y border-trait py-1">
            <Bascule :model-value="prevue.fiche.parti" nom="Le client est parti" @update:model-value="(parti) => programme.agir(ligne!.chambre, { nature: 'cocher', champs: { parti } })" />
            <Bascule :model-value="prevue.fiche.ne_pas_deranger" nom="Ne pas déranger" @update:model-value="(ne_pas_deranger) => programme.agir(ligne!.chambre, { nature: 'cocher', champs: { ne_pas_deranger } })" />
          </div>
          <ActionsChambre :ligne="prevue" />
        </div>
        <div v-else class="p-5">
          <p>Rien n'est prévu dans cette chambre ce jour-là.</p>
          <button v-if="session.peut('fiches.gerer')" type="button" class="btn mt-3" @click="edition = true"><Plus :size="18" />Créer une fiche</button>
        </div>
      </section>
    </div>

    <div class="min-w-0 space-y-4">
      <section class="carte p-5">
        <div class="mb-2 flex items-center gap-2">
          <h2 class="flex-1 font-semibold">Signalements à traiter</h2>
          <button type="button" class="btn" @click="signaler = true"><Plus :size="18" />Signaler</button>
        </div>
        <ul class="space-y-2">
          <li v-for="s in ligne.signalements" :key="s.id"><LigneSignalement :signalement="s" sans-chambre @click="signalementOuvert = s" /></li>
        </ul>
        <p v-if="!ligne.signalements.length" class="text-discret">Aucun.</p>
      </section>

      <section class="carte p-5">
        <h2 class="mb-2 font-semibold">La chambre</h2>
        <p>{{ [ligne.chambre.type, ligne.chambre.lits, ligne.chambre.capacite && `${ligne.chambre.capacite} personnes`].filter(Boolean).join(' · ') || 'Aucune description.' }}</p>
        <p v-if="ligne.chambre.equipements.length" class="mt-1 text-discret">{{ ligne.chambre.equipements.join(', ') }}</p>
        <p v-if="ligne.chambre.notes" class="mt-2 whitespace-pre-line">{{ ligne.chambre.notes }}</p>
      </section>

      <section v-if="historique.length || erreurHistorique" class="carte p-5">
        <h2 class="mb-2 font-semibold">Historique</h2>
        <p v-if="erreurHistorique" class="text-discret">{{ erreurHistorique }}</p>
        <ol class="divide-y divide-trait">
          <li v-for="h in historique" :key="h.id" class="flex justify-between gap-3 py-2">
            <span class="min-w-0 break-words">
              {{ raconter(h, session.fuseau) }}
              <span class="block text-sm text-discret">{{ h.auteur.nom }}</span>
            </span>
            <time class="shrink-0 text-sm text-discret" :datetime="h.cree_le">{{ moment(h.cree_le, session.fuseau, programme.horloge) }}</time>
          </li>
        </ol>
        <button v-if="suivant" type="button" class="btn mt-3 w-full" @click="lireHistorique(suivant)">Voir la suite</button>
      </section>
    </div>
  </div>

  <FormulaireFiche v-if="edition && ligne" :ligne :jour="programme.jour" @fermer="edition = false" />
  <FormulaireSignalement v-if="signaler" :chambre-id="id" @fermer="signaler = false" />
  <DetailSignalement
    v-if="signalementOuvert"
    :key="signalementOuvert.id"
    :signalement="signalementOuvert"
    @fermer="signalementOuvert = null"
    @change="(s) => ((signalementOuvert = s), programme.charger().catch(() => {}))"
  />
</template>
