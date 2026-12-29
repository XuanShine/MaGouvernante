<script setup lang="ts">
import { Plus } from 'lucide-vue-next'
import { onMounted, ref, watch } from 'vue'
import { api, messageDe, obtenir } from '../api/client'
import type { Incident } from '../api/types'
import DetailIncident from '../composants/DetailIncident.vue'
import FormulaireIncident from '../composants/FormulaireIncident.vue'
import LigneIncident from '../composants/LigneIncident.vue'
import { useFile } from '../stores/file'
import { useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

const session = useSession()
const programme = useProgramme()
const file = useFile()

const clos = ref(false)
const incidents = ref<Incident[]>([])
const suivant = ref<number | null>(null)
const chargement = ref(true)
const erreur = ref('')
const ouvert = ref<Incident | null>(null)
const creation = ref(false)
let demande = 0

async function charger(avant?: number) {
  if (!session.hotel) return
  const numero = ++demande
  chargement.value = true
  try {
    const page = await obtenir(
      api.GET('/hotels/{hotel_id}/incidents', {
        params: {
          path: { hotel_id: session.hotel.id },
          query: { statut: clos.value ? ['resolu', 'ignore'] : ['ouvert', 'en_cours'], avant },
        },
      }),
    )
    if (numero !== demande) return
    incidents.value = avant ? [...incidents.value, ...page.elements] : page.elements
    suivant.value = page.suivant
    erreur.value = ''
  } catch (e) {
    if (numero === demande) erreur.value = messageDe(e)
  } finally {
    if (numero === demande) chargement.value = false
  }
}
onMounted(charger)
watch([clos, () => session.hotel?.id], () => {
  incidents.value = []
  void charger()
})
watch(() => programme.versionIncidents, () => charger())
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <h1 class="flex-1 text-2xl font-semibold">Incidents</h1>
    <button type="button" class="btn btn-principal" @click="creation = true"><Plus :size="20" />Signaler</button>
  </div>
  <div class="mb-4 flex gap-2">
    <button type="button" class="puce" :aria-pressed="!clos" @click="clos = false">À traiter</button>
    <button type="button" class="puce" :aria-pressed="clos" @click="clos = true">Terminés</button>
  </div>

  <p v-for="o in clos ? [] : file.enAttente.filter((o) => o.nature === 'incident')" :key="o.numero" class="carte mb-2 border-dashed p-3 text-discret">
    {{ o.emplacement }} : {{ o.corps.titre }} — en attente d'envoi
  </p>
  <p v-if="erreur" class="mb-3 rounded-lg bg-en-cours-clair p-3" role="alert">{{ erreur }}</p>
  <ul class="space-y-2">
    <li v-for="i in incidents" :key="i.id"><LigneIncident :incident="i" @click="ouvert = i" /></li>
  </ul>
  <p v-if="!incidents.length && !erreur" class="py-12 text-center text-discret">
    {{ chargement ? 'Chargement…' : clos ? 'Aucun incident terminé.' : 'Aucun incident à traiter.' }}
  </p>
  <button v-if="suivant" type="button" class="btn mt-4 w-full" :disabled="chargement" @click="charger(suivant)">Voir la suite</button>

  <DetailIncident v-if="ouvert" :key="ouvert.id" :incident="ouvert" @fermer="ouvert = null" @change="(i) => ((ouvert = i), charger())" />
  <FormulaireIncident v-if="creation" @fermer="creation = false" />
</template>
