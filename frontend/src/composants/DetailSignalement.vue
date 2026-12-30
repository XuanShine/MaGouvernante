<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api, obtenir } from '../api/client'
import { nouvelleCle } from '../api/cle'
import type { Signalement } from '../api/types'
import { moment } from '../domaine/dates'
import { useSession } from '../stores/session'
import Bascule from './Bascule.vue'
import Champ from './Champ.vue'
import Feuille from './Feuille.vue'
import { useEnvoi } from './envoi'

const props = defineProps<{ signalement: Signalement }>()
const emit = defineEmits<{ fermer: []; change: [Signalement] }>()
const session = useSession()
const { enCours, message, envoyer } = useEnvoi()
const peutRegler = computed(() => session.peut('signalements.resoudre'))
const chemin = () => ({ hotel_id: session.hotel!.id, signalement_id: props.signalement.id })

const texte = ref('')
/** La même tant que le texte ne change pas : si la réponse se perd, réessayer n'ajoute pas la note deux fois. */
let cle = nouvelleCle()
watch(texte, () => (cle = nouvelleCle()))

async function modifier(body: { resolu?: boolean; urgent?: boolean }) {
  return envoyer(async () =>
    emit('change', await obtenir(api.PATCH('/hotels/{hotel_id}/signalements/{signalement_id}', { params: { path: chemin() }, body }))),
  )
}
async function noter(resolu?: boolean) {
  const params = { path: chemin(), header: { 'Idempotency-Key': `${cle}-${resolu ?? 'note'}` } }
  const ok = await envoyer(async () =>
    emit('change', await obtenir(api.POST('/hotels/{hotel_id}/signalements/{signalement_id}/notes', { params, body: { note: texte.value.trim(), resolu } }))),
  )
  if (ok) texte.value = ''
  return ok
}
/** Avec la note si elle est écrite, sinon tel quel. */
async function regler(resolu: boolean) {
  if (await (texte.value.trim() ? noter(resolu) : modifier({ resolu }))) emit('fermer')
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
        Signalé par {{ signalement.auteur?.nom ?? 'un logiciel' }}, {{ moment(signalement.cree_le, session.fuseau) }}
        <template v-if="signalement.verification_id">, pendant une vérification</template>
      </p>
      <ol v-if="signalement.notes?.length" class="space-y-3" aria-label="Notes">
        <li v-for="n in signalement.notes" :key="n.id" class="border-l-3 border-trait pl-3">
          <p class="break-words whitespace-pre-line">{{ n.note }}</p>
          <p class="text-sm text-discret">{{ n.auteur?.nom ?? 'Un logiciel' }}, {{ moment(n.cree_le, session.fuseau) }}</p>
        </li>
      </ol>
      <p v-if="signalement.resolu_le" class="font-medium text-prete">
        Réglé par {{ signalement.resolu_par?.nom ?? 'un logiciel' }}, {{ moment(signalement.resolu_le, session.fuseau) }}
      </p>

      <Bascule
        v-if="peutRegler && !signalement.resolu_le"
        :model-value="signalement.urgent"
        nom="Urgent"
        :disabled="enCours"
        @update:model-value="(urgent) => modifier({ urgent })"
      />
      <p v-else-if="signalement.urgent" class="font-semibold text-alerte">Urgent</p>

      <Champ nom="Ajouter une note"><textarea v-model="texte" class="saisie" rows="2" maxlength="2000" /></Champ>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <div class="flex gap-2">
        <button type="button" class="btn min-h-14 flex-1" :disabled="enCours || !texte.trim()" @click="noter()">Ajouter note</button>
        <button v-if="peutRegler && signalement.resolu_le" type="button" class="btn min-h-14 flex-1" :disabled="enCours" @click="regler(false)">Rouvrir</button>
        <button v-else-if="peutRegler" type="button" class="btn btn-vert min-h-14 flex-1" :disabled="enCours" @click="regler(true)">C'est réglé</button>
      </div>
    </div>
  </Feuille>
</template>
