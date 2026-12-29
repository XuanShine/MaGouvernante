<script setup lang="ts">
import { reactive, watch } from 'vue'
import { api, obtenir } from '../../api/client'
import Bascule from '../../composants/Bascule.vue'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import { useEnvoi } from '../../composants/envoi'
import { useAvis } from '../../stores/avis'
import { useProgramme } from '../../stores/programme'
import { useSession } from '../../stores/session'

const session = useSession()
const { enCours, message, champs, envoyer } = useEnvoi()
const fuseaux = Intl.supportedValuesOf('timeZone')
const f = reactive({ nom: '', fuseau_horaire: '', controle_obligatoire: true, afficher_nom_client: false, programme_pilote: false })

watch(
  () => session.hotel,
  (h) => {
    if (!h) return
    const { nom, fuseau_horaire, controle_obligatoire, afficher_nom_client, programme_pilote } = h
    Object.assign(f, { nom, fuseau_horaire, controle_obligatoire, afficher_nom_client, programme_pilote })
  },
  { immediate: true },
)

async function enregistrer() {
  const params = { path: { hotel_id: session.hotel!.id } }
  const ok = await envoyer(async () => {
    await obtenir(api.PATCH('/hotels/{hotel_id}', { params, body: { ...f, nom: f.nom.trim() } }))
    await Promise.all([session.actualiser(), useProgramme().chargerReferences()])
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
    <Bascule v-model="f.controle_obligatoire" nom="Contrôle par la gouvernante" aide="Une chambre terminée attend sa validation avant d'être prête." />
    <Bascule v-model="f.afficher_nom_client" nom="Montrer le nom des clients à toute l'équipe" aide="Sinon, seul l'encadrement le voit." />
    <Bascule v-model="f.programme_pilote" nom="Programme tenu par le logiciel de réception" aide="Se met en route au premier envoi du logiciel. À couper pour reprendre la main." />
    <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
    <button class="btn btn-principal" :disabled="enCours">Enregistrer</button>
  </form>
</template>
