<script setup lang="ts">
import { reactive, watch } from 'vue'
import { api, obtenir } from '../../api/client'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import { useEnvoi } from '../../composants/envoi'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

const session = useSession()
const { enCours, message, champs, envoyer } = useEnvoi()
const fuseaux = Intl.supportedValuesOf('timeZone')
const f = reactive({ nom: '', fuseau_horaire: '', heure_planification: '' })

watch(
  () => session.hotel,
  (h) => {
    if (h) Object.assign(f, { nom: h.nom, fuseau_horaire: h.fuseau_horaire, heure_planification: session.heurePlanification })
  },
  { immediate: true },
)

async function enregistrer() {
  const params = { path: { hotel_id: session.hotel!.id } }
  const ok = await envoyer(async () => {
    await obtenir(api.PATCH('/hotels/{hotel_id}', { params, body: { ...f, nom: f.nom.trim() } }))
    await session.actualiser()
  })
  if (ok) useAvis().montrer('Réglages enregistrés')
}
</script>

<template>
  <EnTeteReglage titre="Hôtel" />
  <form class="carte max-w-2xl space-y-4 p-5" @submit.prevent="enregistrer">
    <Champ nom="Nom" :erreur="champs.nom"><input v-model="f.nom" class="saisie" required maxlength="120" /></Champ>
    <Champ nom="Fuseau horaire" aide="Il décide quand commence une nouvelle journée." :erreur="champs.fuseau_horaire">
      <select v-model="f.fuseau_horaire" class="saisie"><option v-for="z in fuseaux" :key="z">{{ z }}</option></select>
    </Champ>
    <Champ
      nom="Heure de planification de la liste pour le lendemain"
      aide="Avant cette heure, « Préparer » s'ouvre sur la date du jour. À partir de cette heure, sur celle du lendemain."
      :erreur="champs.heure_planification"
    >
      <input v-model="f.heure_planification" type="time" class="saisie max-w-40" required />
    </Champ>
    <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
    <button class="btn btn-principal" :disabled="enCours">Enregistrer</button>
  </form>
</template>
