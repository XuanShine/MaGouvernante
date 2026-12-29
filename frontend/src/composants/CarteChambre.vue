<script setup lang="ts">
/** Une chambre dans la liste de travail : l'essentiel, et le bouton suivant sous le pouce. */
import { ChevronRight, CloudUpload, MessageSquareText, TriangleAlert, Users } from 'lucide-vue-next'
import { computed } from 'vue'
import type { Personne } from '../api/types'
import { STATUTS, TYPES, passage } from '../domaine/libelles'
import { pluriel, presents } from '../domaine/lignes'
import { enumerer } from '../domaine/repartition'
import type { LigneAvecFiche } from '../stores/programme'
import { useSession } from '../stores/session'
import ActionsChambre from './ActionsChambre.vue'

const props = defineProps<{ ligne: LigneAvecFiche }>()
/** Ce que la gouvernante a demandé de reprendre. */
const aReprendre = computed(() =>
  props.ligne.fiche.statut === 'a_refaire' ? props.ligne.fiche.verifications.at(-1)?.note : '',
)
/** Une chambre partagée : qui d'autre y est, ou qui d'autre peut la prendre. */
const session = useSession()
const autres = (personnes: Personne[]) =>
  enumerer(personnes.filter((p) => p.utilisateur_id !== session.utilisateurId).map((p) => p.nom))
const collegues = computed(() => {
  const surPlace = autres(presents(props.ligne.fiche))
  if (surPlace) return `En ce moment : ${surPlace}`
  const prevus = autres(props.ligne.fiche.affectes)
  return prevus && `Avec ${prevus}`
})
</script>

<template>
  <article class="carte overflow-hidden">
    <RouterLink :to="`/chambres/${ligne.chambre.id}`" class="flex items-stretch">
      <span
        class="relative flex w-24 shrink-0 flex-col items-center justify-center border-r border-trait px-2 pt-5 pb-3"
        :class="STATUTS[ligne.fiche.statut].plein"
      >
        <span class="absolute top-1.5 size-3.5 oeillet" aria-hidden="true" />
        <span class="font-porte text-4xl leading-none font-semibold">{{ ligne.chambre.nom }}</span>
        <span class="mt-1 text-center text-xs leading-tight font-semibold">{{ STATUTS[ligne.fiche.statut].nom }}</span>
      </span>
      <span class="min-w-0 flex-1 px-3 py-2.5">
        <span class="flex items-center gap-1.5">
          <span class="font-semibold">{{ TYPES[ligne.fiche.type].nom }}</span>
          <CloudUpload v-if="ligne.enAttente" :size="17" class="text-discret" aria-label="Pas encore envoyé" />
        </span>
        <span v-if="passage(ligne.fiche)" class="block">{{ passage(ligne.fiche) }}</span>
        <span v-if="ligne.chambre.lits" class="block text-sm text-discret">{{ ligne.chambre.lits }}</span>
        <span v-if="collegues" class="mt-0.5 flex gap-1.5 text-sm font-medium"><Users :size="16" class="mt-0.5 shrink-0" aria-hidden="true" />{{ collegues }}</span>
        <span v-if="aReprendre" class="mt-1 block text-sm font-semibold text-alerte">{{ aReprendre }}</span>
        <span v-if="ligne.fiche.note" class="mt-1 flex gap-1.5 text-sm font-medium">
          <MessageSquareText :size="16" class="mt-0.5 shrink-0" aria-hidden="true" />
          <span class="line-clamp-2">{{ ligne.fiche.note }}</span>
        </span>
        <span v-if="ligne.signalements.length" class="mt-1 flex gap-1.5 text-sm text-discret">
          <TriangleAlert :size="16" class="mt-0.5" aria-hidden="true" />{{ pluriel(ligne.signalements.length, 'signalement') }}
        </span>
      </span>
      <ChevronRight :size="20" class="mr-2 self-center text-discret" aria-hidden="true" />
    </RouterLink>
    <ActionsChambre compact :ligne class="border-t border-trait p-2" />
  </article>
</template>
