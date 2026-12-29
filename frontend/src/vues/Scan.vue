<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, messageDe, obtenir } from '../api/client'
import { useFile } from '../stores/file'
import { useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

const props = defineProps<{ jeton: string }>()
const routeur = useRouter()
const session = useSession()
const programme = useProgramme()
const file = useFile()
const erreur = ref('')

/** Au premier chargement de la page, le programme et l'index des pastilles arrivent un instant après elle. */
async function chambreConnue() {
  for (let essai = 0; essai < 10; essai++) {
    const id = programme.jetons[props.jeton]
    const ligne = id && programme.lignes.find((l) => l.chambre.id === id)
    if (ligne) return ligne.chambre
    await new Promise((suite) => setTimeout(suite, 50))
  }
  return null
}

async function ouvrir() {
  erreur.value = ''
  try {
    let id: number
    const connue = await chambreConnue()
    if (connue) {
      id = connue.id
      await file.faire(connue, programme.aujourdhui, { nature: 'scan', jeton: props.jeton })
    } else {
      // Pastille d'un autre hôtel, ou posée il y a peu : seul le serveur la connaît.
      const scan = await obtenir(api.POST('/scans', { body: { jeton: props.jeton } }))
      session.choisirHotel(scan.hotel_id)
      id = scan.chambre_id
    }
    programme.scan = { chambre_id: id, jeton: props.jeton, le: Date.now() }
    programme.choisirJour(programme.aujourdhui)
    await routeur.replace(`/chambres/${id}`)
  } catch (e) {
    erreur.value = messageDe(e)
  }
}
onMounted(ouvrir)
</script>

<template>
  <div class="carte mx-auto mt-10 max-w-md p-6 text-center">
    <p v-if="!erreur" role="status">Ouverture de la chambre…</p>
    <template v-else>
      <p class="font-semibold" role="alert">{{ erreur }}</p>
      <div class="mt-4 flex justify-center gap-2">
        <button type="button" class="btn btn-principal" @click="ouvrir">Réessayer</button>
        <RouterLink to="/" class="btn">Voir le programme</RouterLink>
      </div>
    </template>
  </div>
</template>
