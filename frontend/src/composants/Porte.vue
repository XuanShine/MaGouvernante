<script setup lang="ts">
/** L'étiquette de porte : une chambre, lisible de loin. */
import { CloudUpload, MessageSquareText, TriangleAlert, Wrench } from 'lucide-vue-next'
import { computed } from 'vue'
import { TYPES, apparenceDe, passage } from '../domaine/libelles'
import { nomsCourts } from '../domaine/repartition'
import type { Ligne } from '../stores/programme'

const props = defineProps<{ ligne: Ligne; choisie?: boolean }>()
const apparence = computed(() => apparenceDe(props.ligne.fiche))
const urgent = computed(() => props.ligne.signalements.some((s) => s.urgent))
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
      <template v-if="ligne.fiche">
        <span class="font-medium">{{ TYPES[ligne.fiche.type].nom }}</span>
        <span v-if="passage(ligne.fiche)" class="text-discret">{{ passage(ligne.fiche) }}</span>
      </template>
      <span class="mt-auto flex items-center gap-1.5 pt-1">
        <span class="min-w-0 flex-1 truncate" :class="!ligne.fiche?.affectes.length && 'text-discret italic'">
          {{ nomsCourts(ligne.fiche?.affectes ?? []) || (ligne.fiche && ligne.fiche.type !== 'ne_pas_faire' ? 'Personne' : '') }}
        </span>
        <CloudUpload v-if="ligne.enAttente" :size="16" class="shrink-0 text-discret" aria-label="Pas encore envoyé" />
        <MessageSquareText v-if="ligne.fiche?.note" :size="16" class="shrink-0 text-discret" aria-label="Avec une note" />
        <span v-if="ligne.signalements.length" class="flex shrink-0 items-center gap-0.5 font-semibold" :class="urgent ? 'text-alerte' : 'text-discret'">
          <component :is="urgent ? TriangleAlert : Wrench" :size="16" :aria-label="urgent ? 'Signalements, dont un urgent :' : 'Signalements :'" />{{ ligne.signalements.length }}
        </span>
      </span>
    </span>
  </span>
</template>
