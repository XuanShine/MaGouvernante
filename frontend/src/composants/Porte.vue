<script setup lang="ts">
/** L'étiquette de porte : une chambre, lisible de loin. */
import { CloudUpload, Flag, TriangleAlert } from 'lucide-vue-next'
import { computed } from 'vue'
import { CATEGORIES, HORS_SERVICE, STATUTS, passage } from '../domaine/libelles'
import type { Ligne } from '../stores/programme'

const props = defineProps<{ ligne: Ligne; choisie?: boolean }>()
const apparence = computed(() =>
  props.ligne.chambre.hors_service ? HORS_SERVICE : STATUTS[props.ligne.fiche.statut],
)
</script>

<template>
  <span
    class="flex h-full flex-col overflow-hidden rounded-xl border border-trait bg-white text-left shadow-[0_1px_2px_rgb(23_41_77/0.08)]"
    :class="choisie && 'outline-3 outline-offset-1 outline-focus'"
  >
    <span class="relative block border-b border-trait px-3 pt-2 pb-1.5" :class="apparence.plein">
      <span class="absolute top-2 right-2 size-4 oeillet" aria-hidden="true" />
      <span class="block font-porte text-[2rem] leading-none font-semibold">{{ ligne.chambre.nom }}</span>
      <span class="mt-1 flex items-center gap-1 text-sm font-semibold">
        <component :is="apparence.icone" :size="15" class="shrink-0" aria-hidden="true" />{{ apparence.nom }}
      </span>
    </span>
    <span class="flex flex-1 flex-col gap-0.5 px-3 py-2 text-sm">
      <span class="font-medium">{{ CATEGORIES[ligne.fiche.categorie] }}</span>
      <span v-if="passage(ligne.fiche)" class="text-discret">{{ passage(ligne.fiche) }}</span>
      <span class="mt-auto flex items-center gap-1.5 pt-1">
        <span class="min-w-0 flex-1 truncate" :class="ligne.fiche.affectee_a ? '' : 'text-discret italic'">
          {{ ligne.fiche.affectee_a?.nom ?? 'Personne' }}
        </span>
        <CloudUpload v-if="ligne.enAttente" :size="16" class="shrink-0 text-discret" aria-label="Pas encore envoyé" />
        <Flag v-if="ligne.fiche.prioritaire" :size="16" class="shrink-0 fill-alerte text-alerte" aria-label="Prioritaire" />
        <span v-if="ligne.fiche.incidents_ouverts" class="flex shrink-0 items-center gap-0.5 font-semibold text-alerte">
          <TriangleAlert :size="16" aria-label="Incidents ouverts :" />{{ ligne.fiche.incidents_ouverts }}
        </span>
      </span>
    </span>
  </span>
</template>
