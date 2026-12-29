<script setup lang="ts">
import { Nfc } from 'lucide-vue-next'
import { onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { lirePastille, nfcDisponible } from '../domaine/nfc'
import { useAvis } from '../stores/avis'
import Feuille from './Feuille.vue'

const routeur = useRouter()
const avis = useAvis()
const lecture = ref<AbortController | null>(null)

async function lire() {
  const arret = new AbortController()
  lecture.value = arret
  try {
    const jeton = await lirePastille(arret.signal)
    navigator.vibrate?.(60)
    await routeur.push(`/t/${jeton}`)
  } catch {
    if (!arret.signal.aborted) avis.montrer("La lecture NFC n'a pas démarré. Vérifiez qu'elle est activée.", 'erreur')
  } finally {
    arrete()
  }
}
function arrete() {
  lecture.value?.abort()
  lecture.value = null
}
onUnmounted(arrete)
</script>

<template>
  <button v-if="nfcDisponible" type="button" class="btn" @click="lire"><Nfc :size="20" />Scanner</button>
  <Feuille v-if="lecture" titre="Scanner une chambre" @fermer="arrete">
    <p class="flex flex-col items-center gap-4 py-8 text-center text-lg">
      <Nfc :size="56" class="text-laiton" />Approchez le téléphone de la pastille de la chambre.
    </p>
  </Feuille>
</template>
