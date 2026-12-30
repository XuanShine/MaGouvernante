<script setup lang="ts">
import { Plus } from 'lucide-vue-next'
import { computed, ref, shallowRef, watch } from 'vue'
import { api, messageDe, obtenir } from '../api/client'
import type { Signalement } from '../api/types'
import DetailSignalement from '../composants/DetailSignalement.vue'
import FormulaireSignalement from '../composants/FormulaireSignalement.vue'
import LigneSignalement from '../composants/LigneSignalement.vue'
import { useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

const session = useSession()
const programme = useProgramme()

/** Ce qui reste à traiter vient du programme : c'est lisible sans réseau. Ce qui est réglé se lit en ligne. */
const regles = ref(false)
const aTraiter = computed(() => programme.programme?.signalements)
const lus = shallowRef<Signalement[] | null>(null)
const suivant = ref<number | null>(null)
const erreur = ref('')
const ouvert = shallowRef<Signalement | null>(null)
const creation = ref(false)
const liste = computed(() => (regles.value ? lus.value : aTraiter.value))
let demande = 0

async function chargerRegles(avant?: number) {
  if (!session.hotel || !regles.value) return
  const numero = ++demande
  try {
    const page = await obtenir(
      api.GET('/hotels/{hotel_id}/signalements', {
        params: { path: { hotel_id: session.hotel.id }, query: { resolu: true, avant } },
      }),
    )
    if (numero !== demande) return
    lus.value = avant ? [...(lus.value ?? []), ...page.elements] : page.elements
    suivant.value = page.suivant
    erreur.value = ''
  } catch (e) {
    if (numero === demande) erreur.value = messageDe(e)
  }
}
watch([regles, () => session.hotel?.id], () => {
  lus.value = null
  suivant.value = null
  erreur.value = ''
  void chargerRegles()
})

// Une note ajoutée par quelqu'un d'autre s'affiche aussi dans la fenêtre ouverte.
watch(liste, (nouvelle) => {
  ouvert.value = nouvelle?.find((s) => s.id === ouvert.value?.id) ?? ouvert.value
})

function surChange(signalement: Signalement) {
  ouvert.value = signalement
  void programme.charger().catch(() => {})
  void chargerRegles()
}
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <h1 class="flex-1 text-2xl font-semibold">Signalements</h1>
    <button type="button" class="btn btn-principal" @click="creation = true"><Plus :size="20" />Signaler</button>
  </div>
  <div class="mb-4 flex gap-2">
    <button type="button" class="puce" :aria-pressed="!regles" @click="regles = false">
      À traiter <strong v-if="aTraiter">{{ aTraiter.length }}</strong>
    </button>
    <button type="button" class="puce" :aria-pressed="regles" @click="regles = true">Réglés</button>
  </div>

  <p v-if="erreur" class="mb-3 rounded-lg bg-en-cours-clair p-3" role="alert">{{ erreur }}</p>
  <ul class="space-y-2">
    <li v-for="s in liste ?? []" :key="s.id"><LigneSignalement :signalement="s" @click="ouvert = s" /></li>
  </ul>
  <p v-if="!liste?.length && !erreur" class="py-12 text-center text-discret">
    {{ !liste ? programme.erreur || 'Chargement…' : regles ? 'Aucun signalement réglé.' : 'Rien à traiter.' }}
  </p>
  <button v-if="regles && suivant" type="button" class="btn mt-4 w-full" @click="chargerRegles(suivant)">Voir la suite</button>

  <DetailSignalement v-if="ouvert" :key="ouvert.id" :signalement="ouvert" @fermer="ouvert = null" @change="surChange" />
  <FormulaireSignalement v-if="creation" @fermer="creation = false" />
</template>
