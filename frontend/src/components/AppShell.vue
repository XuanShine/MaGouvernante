<script setup lang="ts">
import {
  AlertTriangle,
  Building2,
  ClipboardList,
  LogOut,
  Nfc,
  RefreshCw,
  Settings,
  Users,
  WifiOff,
} from 'lucide-vue-next'
import { computed, onBeforeUnmount, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { isWebNfcSupported, startNfcScan } from '../services/nfc'
import { useAuthStore } from '../stores/auth'
import { useMenageStore } from '../stores/menage'
import { ROLE_LABELS } from '../utils/labels'

const auth = useAuthStore()
const menage = useMenageStore()
const router = useRouter()
const route = useRoute()

const webNfcAvailable = isWebNfcSupported()
const nfcScanning = ref(false)
let stopNfc: (() => void) | null = null

const isAdminSection = computed(() => route.path.startsWith('/admin'))

async function onSwitchHotel(evt: Event) {
  const target = evt.target as HTMLSelectElement
  const hotelId = Number(target.value)
  if (!hotelId) return
  await auth.switchHotel(hotelId)
  await menage.loadProgramme()
  menage.stopSse()
  menage.startSse()
}

async function toggleNfcScan() {
  if (nfcScanning.value) {
    stopNfc?.()
    stopNfc = null
    nfcScanning.value = false
    return
  }
  nfcScanning.value = true
  stopNfc = await startNfcScan(
    (token) => {
      stopNfc?.()
      stopNfc = null
      nfcScanning.value = false
      void router.push({ name: 'nfc-scan', params: { token } })
    },
    (msg) => {
      menage.showToast(msg, 'error')
      stopNfc?.()
      stopNfc = null
      nfcScanning.value = false
    },
  )
}

async function onLogout() {
  menage.stopSse()
  await auth.logout()
  await router.push({ name: 'login' })
}

onBeforeUnmount(() => {
  stopNfc?.()
})
</script>

<template>
  <div class="min-h-screen bg-slate-50 pb-20 text-slate-900">
    <!-- Top bar -->
    <header class="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div class="mx-auto flex max-w-5xl items-center justify-between gap-2 px-3 py-2.5 sm:px-4">
        <div class="flex min-w-0 items-center gap-2.5">
          <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-teal-700 font-bold text-white">
            MG
          </div>
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <select
                v-if="auth.hotelsDisponibles.length > 1"
                :value="auth.hotel?.id"
                class="max-w-[180px] truncate rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-sm font-semibold text-slate-900"
                @change="onSwitchHotel"
              >
                <option v-for="h in auth.hotelsDisponibles" :key="h.id" :value="h.id">
                  {{ h.nom }}
                </option>
              </select>
              <span v-else class="truncate text-sm font-bold text-slate-900">
                {{ auth.hotel?.nom || 'MaGouvernante' }}
              </span>
            </div>
            <p class="truncate text-xs text-slate-500">
              {{ auth.user?.nom }}
              <span v-if="auth.role">· {{ ROLE_LABELS[auth.role] }}</span>
            </p>
          </div>
        </div>

        <div class="flex items-center gap-1.5">
          <button
            v-if="!menage.online || menage.pendingCount > 0"
            type="button"
            class="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold"
            :class="
              menage.online
                ? 'bg-amber-100 text-amber-800 hover:bg-amber-200'
                : 'bg-rose-100 text-rose-800'
            "
            @click="menage.online && menage.syncPending()"
          >
            <WifiOff v-if="!menage.online" class="h-3.5 w-3.5" />
            <RefreshCw v-else class="h-3.5 w-3.5" />
            <span v-if="!menage.online">Hors-ligne</span>
            <span v-if="menage.pendingCount > 0">({{ menage.pendingCount }})</span>
          </button>

          <button
            v-if="webNfcAvailable"
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 text-xs font-semibold transition"
            :class="
              nfcScanning
                ? 'animate-pulse bg-teal-700 text-white shadow-sm'
                : 'border border-teal-200 bg-teal-50 text-teal-800 hover:bg-teal-100'
            "
            @click="toggleNfcScan"
          >
            <Nfc class="h-4 w-4" />
            <span class="hidden sm:inline">{{ nfcScanning ? 'Approchez tag…' : 'Scanner NFC' }}</span>
          </button>

          <button
            type="button"
            title="Déconnexion"
            class="rounded-xl p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
            @click="onLogout"
          >
            <LogOut class="h-4 w-4" />
          </button>
        </div>
      </div>

      <!-- Sub-navigation admin pour écrans manager -->
      <div
        v-if="(auth.isManager || auth.isSuperAdmin) && isAdminSection"
        class="mx-auto flex max-w-5xl gap-1 overflow-x-auto border-t border-slate-100 px-3 py-1.5 sm:px-4"
      >
        <RouterLink
          v-if="auth.isManager"
          to="/admin/structure"
          class="inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-semibold"
          :class="route.name === 'admin-structure' ? 'bg-teal-700 text-white' : 'text-slate-600 hover:bg-slate-100'"
        >
          <Building2 class="h-3.5 w-3.5" />
          Chambres & Étages
        </RouterLink>
        <RouterLink
          v-if="auth.isManager"
          to="/admin/nfc"
          class="inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-semibold"
          :class="route.name === 'admin-nfc' ? 'bg-teal-700 text-white' : 'text-slate-600 hover:bg-slate-100'"
        >
          <Nfc class="h-3.5 w-3.5" />
          Pastilles NFC
        </RouterLink>
        <RouterLink
          v-if="auth.isManager"
          to="/admin/equipe"
          class="inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-semibold"
          :class="route.name === 'admin-equipe' ? 'bg-teal-700 text-white' : 'text-slate-600 hover:bg-slate-100'"
        >
          <Users class="h-3.5 w-3.5" />
          Équipe
        </RouterLink>
        <RouterLink
          to="/admin/parametres"
          class="inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-semibold"
          :class="route.name === 'admin-parametres' ? 'bg-teal-700 text-white' : 'text-slate-600 hover:bg-slate-100'"
        >
          <Settings class="h-3.5 w-3.5" />
          Paramètres
        </RouterLink>
      </div>
    </header>

    <!-- Toast -->
    <div v-if="menage.toast" class="fixed inset-x-0 top-16 z-40 mx-auto max-w-md px-3">
      <div
        class="rounded-xl border px-4 py-2.5 text-sm font-medium shadow-lg"
        :class="{
          'border-emerald-200 bg-emerald-50 text-emerald-900': menage.toast.kind === 'success',
          'border-amber-200 bg-amber-50 text-amber-900': menage.toast.kind === 'warning',
          'border-rose-200 bg-rose-50 text-rose-900': menage.toast.kind === 'error',
          'border-slate-200 bg-white text-slate-900': menage.toast.kind === 'info',
        }"
      >
        {{ menage.toast.text }}
      </div>
    </div>

    <!-- Main -->
    <main class="mx-auto max-w-5xl px-3 py-4 sm:px-4">
      <slot />
    </main>

    <!-- Bottom navigation -->
    <nav class="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white/95 backdrop-blur">
      <div class="mx-auto flex max-w-5xl items-center justify-around py-1.5">
        <RouterLink
          to="/"
          class="flex flex-col items-center gap-0.5 rounded-xl px-3 py-1 text-xs font-medium"
          :class="route.name === 'dashboard' || route.name === 'room-detail' ? 'text-teal-700' : 'text-slate-500'"
        >
          <ClipboardList class="h-5 w-5" />
          <span>Ménage</span>
        </RouterLink>

        <RouterLink
          to="/incidents"
          class="flex flex-col items-center gap-0.5 rounded-xl px-3 py-1 text-xs font-medium"
          :class="route.name === 'incidents' ? 'text-teal-700' : 'text-slate-500'"
        >
          <AlertTriangle class="h-5 w-5" />
          <span>Incidents</span>
        </RouterLink>

        <RouterLink
          v-if="auth.isManager"
          to="/admin/nfc"
          class="flex flex-col items-center gap-0.5 rounded-xl px-3 py-1 text-xs font-medium"
          :class="route.name === 'admin-nfc' ? 'text-teal-700' : 'text-slate-500'"
        >
          <Nfc class="h-5 w-5" />
          <span>NFC</span>
        </RouterLink>

        <RouterLink
          :to="auth.isManager ? '/admin/structure' : '/admin/parametres'"
          class="flex flex-col items-center gap-0.5 rounded-xl px-3 py-1 text-xs font-medium"
          :class="isAdminSection && route.name !== 'admin-nfc' ? 'text-teal-700' : 'text-slate-500'"
        >
          <Settings class="h-5 w-5" />
          <span>{{ auth.isManager ? 'Gestion' : 'Compte' }}</span>
        </RouterLink>
      </div>
    </nav>
  </div>
</template>
