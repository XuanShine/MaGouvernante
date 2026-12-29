<script setup lang="ts">
import { computed, ref } from 'vue'
import { api, obtenir } from '../api/client'
import type { Incident, StatutIncident } from '../api/types'
import { moment } from '../domaine/dates'
import { CATEGORIES_INCIDENT, GRAVITES, STATUTS_INCIDENT } from '../domaine/libelles'
import { useSession } from '../stores/session'
import Champ from './Champ.vue'
import Feuille from './Feuille.vue'
import { useEnvoi } from './envoi'

const props = defineProps<{ incident: Incident }>()
const emit = defineEmits<{ fermer: []; change: [Incident] }>()
const session = useSession()
const { enCours, message, envoyer } = useEnvoi()
const commentaire = ref(props.incident.commentaire_resolution)
const clos = computed(() => ['resolu', 'ignore'].includes(props.incident.statut))

async function passer(statut: StatutIncident) {
  await envoyer(async () => {
    const maj = await obtenir(
      api.PATCH('/hotels/{hotel_id}/incidents/{incident_id}', {
        params: { path: { hotel_id: session.hotel!.id, incident_id: props.incident.id } },
        body: { statut, commentaire_resolution: commentaire.value.trim() },
      }),
    )
    emit('change', maj)
    if (statut !== 'en_cours') emit('fermer')
  })
}
</script>

<template>
  <Feuille :titre="incident.emplacement" @fermer="emit('fermer')">
    <div class="space-y-4">
      <div>
        <h3 class="text-xl font-semibold">{{ incident.titre }}</h3>
        <p class="mt-1 flex flex-wrap items-center gap-2 text-sm">
          <span class="rounded-full px-2.5 py-1 font-semibold" :class="GRAVITES[incident.gravite].classe">{{ GRAVITES[incident.gravite].nom }}</span>
          <span>{{ CATEGORIES_INCIDENT[incident.categorie].nom }}</span>
          <span class="text-discret">{{ STATUTS_INCIDENT[incident.statut] }}</span>
        </p>
      </div>
      <p v-if="incident.description" class="whitespace-pre-line">{{ incident.description }}</p>
      <div v-if="incident.photos.length" class="grid grid-cols-2 gap-2">
        <a v-for="(photo, rang) in incident.photos" :key="photo.id" :href="photo.url" target="_blank" rel="noopener">
          <img :src="photo.url" :alt="`Photo ${rang + 1}`" loading="lazy" class="aspect-square w-full rounded-lg object-cover" />
        </a>
      </div>
      <p class="text-sm text-discret">
        Signalé par {{ incident.signale_par?.nom ?? 'le logiciel de réception' }}, {{ moment(incident.signale_le, session.fuseau) }}
        <template v-if="incident.clos_le">
          <br />Clos par {{ incident.clos_par?.nom ?? '—' }}, {{ moment(incident.clos_le, session.fuseau) }}
        </template>
      </p>

      <template v-if="session.peut('incidents.traiter')">
        <Champ v-if="!clos" nom="Ce qui a été fait (facultatif)">
          <textarea v-model="commentaire" class="saisie" rows="2" maxlength="2000" />
        </Champ>
        <p v-else-if="incident.commentaire_resolution" class="whitespace-pre-line">{{ incident.commentaire_resolution }}</p>
        <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
        <div class="flex flex-wrap gap-2">
          <template v-if="!clos">
            <button type="button" class="btn btn-principal flex-1 basis-full" :disabled="enCours" @click="passer('resolu')">C'est réparé</button>
            <button v-if="incident.statut === 'ouvert'" type="button" class="btn flex-1" :disabled="enCours" @click="passer('en_cours')">Je m'en occupe</button>
            <button type="button" class="btn flex-1" :disabled="enCours" @click="passer('ignore')">Sans suite</button>
          </template>
          <button v-else type="button" class="btn flex-1" :disabled="enCours" @click="passer('ouvert')">Rouvrir</button>
        </div>
      </template>
      <p v-else-if="incident.commentaire_resolution" class="whitespace-pre-line">{{ incident.commentaire_resolution }}</p>
    </div>
  </Feuille>
</template>
