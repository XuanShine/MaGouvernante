<script setup lang="ts">
import { Nfc } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { resolveTokenOffline } from '../services/offline'

const route = useRoute()
const router = useRouter()
const error = ref('')

onMounted(async () => {
  const token = String(route.params.token || '')
  if (!token) {
    error.value = 'Jeton NFC manquant'
    return
  }

  try {
    const res = await api.resolveTag(token)
    await router.replace({
      name: 'room-detail',
      params: { id: res.chambre_id },
      query: { via_nfc: '1', token: res.token },
    })
  } catch (err) {
    if (err instanceof ApiError && err.isNetworkError) {
      const offline = await resolveTokenOffline(token)
      if (offline) {
        await router.replace({
          name: 'room-detail',
          params: { id: offline.chambre_id },
          query: { via_nfc: '1', token: offline.token, offline: '1' },
        })
        return
      }
      error.value = 'Hors-ligne : cette pastille NFC n’est pas encore dans le cache de cet appareil.'
      return
    }
    error.value = err instanceof ApiError ? err.detail : 'Pastille NFC invalide ou révoquée'
  }
})
</script>

<template>
  <AppShell>
    <div class="mx-auto mt-10 max-w-sm rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm">
      <div class="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-teal-50 text-teal-700">
        <Nfc class="h-6 w-6" />
      </div>
      <h2 class="text-lg font-bold text-slate-900">Lecture pastille NFC</h2>
      <p v-if="!error" class="mt-2 text-sm text-slate-600">Ouverture de la fiche chambre…</p>
      <template v-else>
        <p class="mt-2 rounded-xl bg-rose-50 px-3 py-2 text-sm font-medium text-rose-700">{{ error }}</p>
        <button
          type="button"
          class="mt-4 w-full rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white"
          @click="router.replace({ name: 'dashboard' })"
        >
          Retour au tableau ménage
        </button>
      </template>
    </div>
  </AppShell>
</template>
