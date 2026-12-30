<script setup lang="ts">
import { Camera, CloudUpload, MessageSquare, TriangleAlert, Wrench } from 'lucide-vue-next'
import type { Signalement } from '../api/types'
import { moment } from '../domaine/dates'
import { useSession } from '../stores/session'

/** Un signalement fait ici et pas encore envoyé porte un identifiant négatif : il ne s'ouvre pas. */
defineProps<{ signalement: Signalement; sansChambre?: boolean }>()
const session = useSession()
</script>

<template>
  <button
    type="button"
    class="carte flex w-full items-start gap-3 p-3 text-left enabled:hover:border-marine disabled:cursor-default disabled:border-dashed"
    :disabled="signalement.id < 0"
  >
    <component
      :is="signalement.urgent ? TriangleAlert : Wrench"
      :size="22"
      class="mt-0.5 shrink-0"
      :class="signalement.urgent ? 'text-alerte' : 'text-discret'"
      aria-hidden="true"
    />
    <span class="min-w-0 flex-1">
      <span class="line-clamp-3 font-semibold break-words">{{ signalement.note }}</span>
      <span class="block text-sm text-discret">
        <template v-if="!sansChambre">{{ signalement.chambre_nom ? `Chambre ${signalement.chambre_nom}` : 'Hors chambre' }} · </template>
        {{ signalement.auteur?.nom ?? 'Logiciel de réception' }} · {{ moment(signalement.cree_le, session.fuseau) }}
        <Camera v-if="signalement.photos.length" :size="15" class="ml-1 inline" aria-label="Avec photo" />
        <!-- Un programme gardé sur le téléphone par une ancienne version n'a pas de notes. -->
        {{ ' ' }}<span v-if="signalement.notes?.length" class="whitespace-nowrap">
          <MessageSquare :size="15" class="mr-0.5 inline" aria-label="Notes :" />{{ signalement.notes.length }}
        </span>
        <template v-if="signalement.id < 0"><br /><CloudUpload :size="15" class="mr-1 inline" aria-hidden="true" />En attente d'envoi</template>
      </span>
    </span>
    <span v-if="signalement.urgent" class="rounded-full bg-alerte-clair px-2.5 py-1 text-sm font-semibold text-alerte">Urgent</span>
  </button>
</template>
