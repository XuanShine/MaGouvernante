<script setup lang="ts">
/** Une chambre dans la liste de travail : l'essentiel, et le bouton suivant sous le pouce. */
import { ChevronRight, CloudUpload, Flag, MessageSquareText, TriangleAlert } from 'lucide-vue-next'
import { CATEGORIES, HORS_SERVICE, STATUTS, occupants, passage } from '../domaine/libelles'
import type { Ligne } from '../stores/programme'
import ActionsStatut from './ActionsStatut.vue'

defineProps<{ ligne: Ligne }>()
</script>

<template>
  <article class="carte overflow-hidden">
    <RouterLink :to="`/chambres/${ligne.chambre.id}`" class="flex items-stretch">
      <span
        class="relative flex w-24 shrink-0 flex-col items-center justify-center border-r border-trait px-2 pt-5 pb-3"
        :class="(ligne.chambre.hors_service ? HORS_SERVICE : STATUTS[ligne.fiche.statut]).plein"
      >
        <span class="absolute top-1.5 size-3.5 oeillet" aria-hidden="true" />
        <span class="font-porte text-4xl leading-none font-semibold">{{ ligne.chambre.nom }}</span>
        <span class="mt-1 text-center text-xs leading-tight font-semibold">
          {{ (ligne.chambre.hors_service ? HORS_SERVICE : STATUTS[ligne.fiche.statut]).nom }}
        </span>
      </span>
      <span class="min-w-0 flex-1 px-3 py-2.5">
        <span class="flex items-center gap-1.5">
          <span class="font-semibold">{{ CATEGORIES[ligne.fiche.categorie] }}</span>
          <Flag v-if="ligne.fiche.prioritaire" :size="17" class="fill-alerte text-alerte" aria-label="Prioritaire" />
          <CloudUpload v-if="ligne.enAttente" :size="17" class="text-discret" aria-label="Pas encore envoyé" />
        </span>
        <span v-if="passage(ligne.fiche)" class="block">{{ passage(ligne.fiche) }}</span>
        <span class="block text-sm text-discret">
          {{ [ligne.chambre.lits, occupants(ligne.fiche)].filter(Boolean).join(' · ') }}
        </span>
        <span v-if="ligne.fiche.consignes || ligne.fiche.note" class="mt-1 flex gap-1.5 text-sm font-medium">
          <MessageSquareText :size="16" class="mt-0.5 shrink-0" aria-hidden="true" />
          <span class="line-clamp-2">{{ [ligne.fiche.consignes, ligne.fiche.note].filter(Boolean).join(' — ') }}</span>
        </span>
        <span v-if="ligne.fiche.incidents_ouverts" class="mt-1 flex gap-1.5 text-sm font-semibold text-alerte">
          <TriangleAlert :size="16" class="mt-0.5" aria-hidden="true" />
          {{ ligne.fiche.incidents_ouverts }} incident{{ ligne.fiche.incidents_ouverts > 1 ? 's' : '' }}
        </span>
      </span>
      <ChevronRight :size="20" class="mr-2 self-center text-discret" aria-hidden="true" />
    </RouterLink>
    <ActionsStatut v-if="ligne.fiche.statut !== 'prete'" compact :ligne class="border-t border-trait p-2" />
  </article>
</template>
