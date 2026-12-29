<script setup lang="ts">
/** Ce qu'il y a à faire dans une chambre : le type d'un geste, le reste si besoin. */
import { ChevronDown } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import type { FicheMenage, Programme, TypeMenage } from '../api/types'
import { TYPES } from '../domaine/libelles'
import type { Saisie } from '../domaine/preparation'
import { appliquer, nomsCourts } from '../domaine/repartition'
import Champ from './Champ.vue'
import ChoixPersonnes from './ChoixPersonnes.vue'

const props = defineProps<{
  chambre: string
  /** La fiche telle qu'elle est enregistrée, s'il y en a une. */
  fiche: FicheMenage | null
  /** Absent : la personne ne peut pas répartir le travail. */
  affectables?: Programme['affectables']
  toutMontrer?: boolean
}>()
const saisie = defineModel<Saisie>({ required: true })

const commencee = computed(() => !!props.fiche && props.fiche.menages.length + props.fiche.verifications.length > 0)
const dejaFaite = computed(() => props.fiche?.prete && saisie.value.type !== props.fiche.type)
const ouvert = ref(false)
/** Une personne prévue peut avoir changé de rôle ou quitté l'hôtel : son nom reste affiché. */
const personnes = computed(() => {
  const liste = props.affectables ?? []
  const parties = props.fiche?.affectes.filter((p) => !liste.some((a) => a.utilisateur_id === p.utilisateur_id)) ?? []
  return [...parties, ...liste]
})
const choisies = computed(() => personnes.value.filter((p) => saisie.value.affecte_ids.includes(p.utilisateur_id)))
const details = computed(() => {
  const { type, heure_depart, heure_arrivee, note } = saisie.value
  return props.toutMontrer || ouvert.value || type === 'depart' || !!(heure_depart || heure_arrivee || note)
})

function choisir(type: TypeMenage) {
  // Toucher le type déjà choisi le retire : la chambre n'aura pas de fiche.
  saisie.value.type = saisie.value.type === type && !commencee.value ? null : type
}
</script>

<template>
  <div class="@container space-y-3">
    <div class="grid grid-cols-3 gap-1.5 @max-[15rem]:grid-cols-2 @xl:flex @xl:flex-wrap" role="group" :aria-label="`À faire, chambre ${chambre}`">
      <button
        v-for="(t, cle) in TYPES"
        :key="cle"
        type="button"
        class="puce min-h-11 justify-center px-0.5 text-[0.8125rem] @xl:px-3.5 @xl:text-base"
        :aria-pressed="saisie.type === cle"
        :aria-label="t.nom"
        :title="t.aide && `${t.nom}, ${t.aide}`"
        @click="choisir(cle)"
      >
        <span class="@xl:hidden">{{ t.court ?? t.nom }}</span><span class="hidden @xl:inline">{{ t.nom }}</span>
      </button>
    </div>
    <p v-if="dejaFaite" class="rounded-lg bg-en-cours-clair p-3 text-sm font-medium">
      Cette chambre est déjà faite, et le restera. Si elle doit l'être de nouveau, la gouvernante la marque « À refaire ».
    </p>
    <div v-if="saisie.type" class="flex flex-wrap items-end gap-3">
      <template v-if="details">
        <Champ nom="Départ prévu" class="w-[calc(50%-0.375rem)] @xl:w-32"><input v-model="saisie.heure_depart" type="time" class="saisie" /></Champ>
        <Champ nom="Arrivée prévue" class="w-[calc(50%-0.375rem)] @xl:w-32"><input v-model="saisie.heure_arrivee" type="time" class="saisie" /></Champ>
      </template>
      <div v-if="affectables" class="w-full @xl:w-52">
        <span class="mb-1 block text-sm font-medium">Confiée à</span>
        <ChoixPersonnes
          class="saisie"
          :titre="`Confier la chambre ${chambre} à`"
          :personnes
          :chambres="[saisie.affecte_ids]"
          @change="(c) => (saisie.affecte_ids = appliquer(saisie.affecte_ids, c))"
        >
          {{ nomsCourts(choisies) || 'Personne' }}
        </ChoixPersonnes>
      </div>
      <Champ v-if="details" nom="Note" class="w-full @xl:w-auto @xl:min-w-64 @xl:flex-1">
        <textarea v-model="saisie.note" class="saisie block" rows="1" maxlength="2000" :placeholder="TYPES[saisie.type].aide?.includes('note') ? 'À préciser ici' : 'Lit bébé, consigne…'" />
      </Champ>
      <button v-else type="button" class="flex min-h-11 items-center gap-1 text-sm font-medium text-discret underline" @click="ouvert = true">
        <ChevronDown :size="16" aria-hidden="true" />Heures et note
      </button>
    </div>
  </div>
</template>
