<script setup lang="ts">
import { api, obtenir } from '../api/client'
import type { Signalement } from '../api/types'
import { moment } from '../domaine/dates'
import { useSession } from '../stores/session'
import Bascule from './Bascule.vue'
import Feuille from './Feuille.vue'
import { useEnvoi } from './envoi'

const props = defineProps<{ signalement: Signalement }>()
const emit = defineEmits<{ fermer: []; change: [Signalement] }>()
const session = useSession()
const { enCours, message, envoyer } = useEnvoi()

async function modifier(body: { resolu?: boolean; urgent?: boolean }) {
  const ok = await envoyer(async () => {
    const path = { hotel_id: session.hotel!.id, signalement_id: props.signalement.id }
    emit('change', await obtenir(api.PATCH('/hotels/{hotel_id}/signalements/{signalement_id}', { params: { path }, body })))
  })
  if (ok && body.resolu !== undefined) emit('fermer')
}
</script>

<template>
  <Feuille :titre="signalement.chambre_nom ? `Chambre ${signalement.chambre_nom}` : 'Hors chambre'" @fermer="emit('fermer')">
    <div class="space-y-4">
      <p class="text-lg font-medium break-words whitespace-pre-line">{{ signalement.note }}</p>
      <div v-if="signalement.photos.length" class="grid grid-cols-2 gap-2">
        <a v-for="(photo, rang) in signalement.photos" :key="photo.id" :href="photo.url" target="_blank" rel="noopener">
          <img :src="photo.url" :alt="`Photo ${rang + 1}`" loading="lazy" class="aspect-square w-full rounded-lg object-cover" />
        </a>
      </div>
      <p class="text-sm text-discret">
        Signalé par {{ signalement.auteur?.nom ?? 'le logiciel de réception' }}, {{ moment(signalement.cree_le, session.fuseau) }}
        <template v-if="signalement.verification_id">, pendant une vérification</template>
        <template v-if="signalement.resolu_le">
          <br />Réglé par {{ signalement.resolu_par?.nom ?? '—' }}, {{ moment(signalement.resolu_le, session.fuseau) }}
        </template>
      </p>

      <template v-if="session.peut('signalements.resoudre')">
        <Bascule
          v-if="!signalement.resolu_le"
          :model-value="signalement.urgent"
          nom="Urgent"
          :disabled="enCours"
          @update:model-value="(urgent) => modifier({ urgent })"
        />
        <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
        <button v-if="signalement.resolu_le" type="button" class="btn w-full" :disabled="enCours" @click="modifier({ resolu: false })">Rouvrir</button>
        <button v-else type="button" class="btn btn-principal min-h-14 w-full text-lg" :disabled="enCours" @click="modifier({ resolu: true })">C'est réglé</button>
      </template>
      <p v-else-if="signalement.urgent" class="font-semibold text-alerte">Urgent</p>
    </div>
  </Feuille>
</template>
