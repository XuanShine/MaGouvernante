<script setup lang="ts">
import { Camera } from 'lucide-vue-next'
import type { Incident } from '../api/types'
import { moment } from '../domaine/dates'
import { CATEGORIES_INCIDENT, GRAVITES, STATUTS_INCIDENT } from '../domaine/libelles'
import { useSession } from '../stores/session'

defineProps<{ incident: Incident; sansEmplacement?: boolean }>()
const session = useSession()
</script>

<template>
  <button type="button" class="carte flex w-full items-center gap-3 p-3 text-left hover:border-marine">
    <component :is="CATEGORIES_INCIDENT[incident.categorie].icone" :size="22" class="shrink-0 text-discret" aria-hidden="true" />
    <span class="min-w-0 flex-1">
      <span class="block font-semibold">{{ incident.titre }}</span>
      <span class="block text-sm text-discret">
        <template v-if="!sansEmplacement">{{ incident.emplacement }} · </template>
        {{ STATUTS_INCIDENT[incident.statut] }} · {{ moment(incident.signale_le, session.fuseau) }}
        <Camera v-if="incident.photos.length" :size="15" class="ml-1 inline" aria-label="Avec photo" />
      </span>
    </span>
    <span class="rounded-full px-2.5 py-1 text-sm font-semibold" :class="GRAVITES[incident.gravite].classe">{{ GRAVITES[incident.gravite].nom }}</span>
  </button>
</template>
