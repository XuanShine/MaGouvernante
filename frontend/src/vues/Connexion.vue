<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Champ from '../composants/Champ.vue'
import { useEnvoi } from '../composants/envoi'
import { useSession } from '../stores/session'

const session = useSession()
const route = useRoute()
const routeur = useRouter()
const { enCours, message, envoyer } = useEnvoi()
const identifiant = ref('')
const motDePasse = ref('')

async function connecter() {
  if (!(await envoyer(() => session.connecter(identifiant.value, motDePasse.value)))) return
  const suite = route.query.suite
  // Seulement une adresse de l'application : « //ailleurs » mènerait à un autre site.
  await routeur.replace(typeof suite === 'string' && /^\/(?![/\\])/.test(suite) ? suite : '/')
}
</script>

<template>
  <main class="grid min-h-dvh place-items-center bg-marine px-4 py-8">
    <form class="relative w-full max-w-sm rounded-2xl bg-white px-6 pt-16 pb-6 shadow-xl" @submit.prevent="connecter">
      <span class="absolute top-5 left-1/2 size-8 -translate-x-1/2 rounded-full bg-marine ring-2 ring-laiton ring-offset-2" aria-hidden="true" />
      <h1 class="mb-6 text-center font-porte text-4xl font-semibold text-marine">MaGouvernante</h1>
      <div class="space-y-4">
        <Champ nom="Identifiant">
          <input v-model="identifiant" class="saisie" required autocomplete="username" autocapitalize="none" autocorrect="off" spellcheck="false" />
        </Champ>
        <Champ nom="Mot de passe">
          <input v-model="motDePasse" type="password" class="saisie" required autocomplete="current-password" />
        </Champ>
        <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
        <button class="btn btn-principal min-h-12 w-full" :disabled="enCours">{{ enCours ? 'Connexion…' : 'Se connecter' }}</button>
      </div>
    </form>
  </main>
</template>
