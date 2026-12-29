<script setup lang="ts">
import { useRegisterSW } from 'virtual:pwa-register/vue'
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Cadre from './composants/Cadre.vue'
import Confirmation from './composants/Confirmation.vue'
import { baseBloquee } from './hors-ligne/base'
import { useAvis } from './stores/avis'
import { useSession } from './stores/session'

const session = useSession()
const avis = useAvis()
const route = useRoute()
const routeur = useRouter()

// Session fermée ou expirée pendant l'utilisation : on revient où l'on était après la connexion.
watch(
  () => session.compte,
  (compte) => {
    if (!compte && !route.meta.publique) void routeur.push({ path: '/connexion', query: { suite: route.fullPath } })
  },
)

// Départ pointé, minuit passé, ou rôle qui vient de passer au pointage : l'écran ouvert se ferme.
watch(
  () => session.doitPointer,
  (oui) => {
    if (oui) void routeur.push('/reglages')
  },
)

// La mise à jour attend l'accord de la personne : un rechargement forcé effacerait une saisie en cours.
const { needRefresh, updateServiceWorker } = useRegisterSW({
  onRegisteredSW: (_adresse, enregistrement) => {
    if (enregistrement) setInterval(() => enregistrement.update().catch(() => {}), 60 * 60_000)
  },
})
</script>

<template>
  <Cadre v-if="session.compte && !route.meta.publique"><RouterView /></Cadre>
  <!-- À la déconnexion, l'écran quitté ne doit pas se redessiner sans compte. -->
  <RouterView v-else-if="route.meta.publique" />
  <Confirmation />

  <div
    class="pointer-events-none fixed inset-x-0 bottom-20 z-50 mx-auto flex w-full max-w-md flex-col gap-2 px-3 md:bottom-6"
    aria-live="polite"
  >
    <p v-if="baseBloquee" class="rounded-xl bg-alerte px-4 py-3 font-medium text-white shadow-lg">
      Un autre onglet utilise une ancienne version de MaGouvernante. Fermez-le pour pouvoir enregistrer ici.
    </p>
    <div v-if="needRefresh" class="pointer-events-auto flex items-center gap-3 rounded-xl bg-marine p-3 text-white shadow-lg">
      <span class="flex-1">Une nouvelle version est prête.</span>
      <button type="button" class="btn" @click="updateServiceWorker()">Mettre à jour</button>
    </div>
    <button
      v-for="a in avis.liste"
      :key="a.id"
      type="button"
      class="pointer-events-auto rounded-xl px-4 py-3 text-left font-medium text-white shadow-lg"
      :class="a.ton === 'erreur' ? 'bg-alerte' : 'bg-marine'"
      :role="a.ton === 'erreur' ? 'alert' : undefined"
      @click="avis.retirer(a.id)"
    >
      {{ a.texte }}
    </button>
  </div>
</template>
