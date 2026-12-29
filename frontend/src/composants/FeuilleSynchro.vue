<script setup lang="ts">
import { CloudUpload, RefreshCw, TriangleAlert } from 'lucide-vue-next'
import { computed } from 'vue'
import { joignable } from '../api/client'
import { moment } from '../domaine/dates'
import { STATUTS } from '../domaine/libelles'
import type { Operation } from '../hors-ligne/base'
import { useFile } from '../stores/file'
import { useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'
import Feuille from './Feuille.vue'

const emit = defineEmits<{ fermer: [] }>()
const file = useFile()
const session = useSession()
const programme = useProgramme()
const vide = computed(() => !file.operations.length)

function decrire(o: Operation): string {
  switch (o.nature) {
    case 'transition':
      return STATUTS[o.vers].nom
    case 'note':
      return `Note : ${o.note || '(effacée)'}`
    case 'scan':
      return 'Pastille scannée'
    case 'incident':
      return `Incident : ${o.corps.titre}${o.photos.length ? ` (${o.photos_envoyees}/${o.photos.length} photos envoyées)` : ''}`
  }
}
</script>

<template>
  <Feuille titre="Envoi des actions" @fermer="emit('fermer')">
    <div class="space-y-5">
      <p v-if="!joignable" class="rounded-lg bg-en-cours-clair p-3">
        Le serveur est injoignable. Vous pouvez continuer à travailler : vos actions sont gardées sur ce téléphone et
        partiront dès le retour du réseau.
      </p>
      <p v-else-if="vide">Tout est envoyé.</p>
      <p v-if="programme.luLe" class="text-sm text-discret">Programme reçu : {{ moment(programme.luLe, session.fuseau) }}</p>

      <section v-if="file.refusees.length">
        <h3 class="mb-2 flex items-center gap-2 font-semibold text-alerte"><TriangleAlert :size="18" />Refusées par le serveur</h3>
        <ul class="space-y-2">
          <li v-for="o in file.refusees" :key="o.numero" class="carte flex items-center gap-3 p-3">
            <span class="min-w-0 flex-1">
              <span class="block font-semibold">{{ o.emplacement }} : {{ decrire(o) }}</span>
              <span class="block text-sm">{{ o.erreur }}</span>
              <span class="block text-sm text-discret">{{ moment(o.effectue_le, session.fuseau) }}</span>
            </span>
            <button type="button" class="btn" @click="file.oublier(o)">Compris</button>
          </li>
        </ul>
      </section>

      <section v-if="file.enAttente.length">
        <h3 class="mb-2 flex items-center gap-2 font-semibold"><CloudUpload :size="18" />En attente d'envoi</h3>
        <ul class="divide-y divide-trait">
          <li v-for="o in file.enAttente" :key="o.numero" class="flex justify-between gap-3 py-2">
            <span>{{ o.emplacement }} : {{ decrire(o) }}</span>
            <span class="shrink-0 text-discret">{{ moment(o.effectue_le, session.fuseau) }}</span>
          </li>
        </ul>
        <button type="button" class="btn mt-3 w-full" @click="file.vider()"><RefreshCw :size="18" />Réessayer maintenant</button>
      </section>
    </div>
  </Feuille>
</template>
