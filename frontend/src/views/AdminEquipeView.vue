<script setup lang="ts">
import { KeyRound, Plus, UserCheck, UserX } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { useAuthStore } from '../stores/auth'
import { useMenageStore } from '../stores/menage'
import type { MembreHotel, RoleHotel } from '../types/api'
import { ROLE_LABELS } from '../utils/labels'

const auth = useAuthStore()
const menage = useMenageStore()

const membres = ref<MembreHotel[]>([])
const form = ref({
  identifiant: '',
  nom: '',
  email: '',
  password: '',
  role: 'femme_de_menage' as RoleHotel,
})

async function loadEquipe() {
  try {
    membres.value = await api.listEquipe()
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur chargement équipe', 'error')
  }
}

async function createMembre() {
  try {
    await api.createMembre({
      identifiant: form.value.identifiant,
      nom: form.value.nom,
      email: form.value.email || null,
      password: form.value.password || undefined,
      role: form.value.role,
    })
    form.value = { identifiant: '', nom: '', email: '', password: '', role: 'femme_de_menage' }
    await loadEquipe()
    menage.showToast('Membre ajouté à l’hôtel', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur création membre', 'error')
  }
}

async function changeRole(m: MembreHotel, evt: Event) {
  const role = (evt.target as HTMLSelectElement).value as RoleHotel
  try {
    await api.updateMembre(m.membre_id, { role })
    await loadEquipe()
    menage.showToast('Rôle mis à jour', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur modification rôle', 'error')
    await loadEquipe()
  }
}

async function toggleActif(m: MembreHotel) {
  try {
    await api.updateMembre(m.membre_id, { actif: !m.actif })
    await loadEquipe()
    menage.showToast(m.actif ? 'Accès désactivé' : 'Accès réactivé', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur mise à jour', 'error')
  }
}

async function revoquerSessions(m: MembreHotel) {
  try {
    const res = await api.revoquerSessionsMembre(m.membre_id)
    menage.showToast(`${res.revoquees} session(s) révoquée(s)`, 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur révocation', 'error')
  }
}

onMounted(loadEquipe)
</script>

<template>
  <AppShell>
    <div class="space-y-6">
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h1 class="mb-3 text-lg font-bold text-slate-900">Ajouter un membre</h1>
        <form class="grid gap-2.5 sm:grid-cols-2" @submit.prevent="createMembre">
          <input
            v-model="form.identifiant"
            type="text"
            required
            placeholder="Identifiant (ex. lucie)"
            class="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="form.nom"
            type="text"
            required
            placeholder="Nom affiché"
            class="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="form.password"
            type="password"
            placeholder="Mot de passe (si nouveau compte)"
            class="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <select v-model="form.role" class="rounded-xl border border-slate-300 px-3 py-2 text-sm">
            <option v-for="(label, key) in ROLE_LABELS" :key="key" :value="key" :disabled="key === 'admin' && !auth.isAdmin">
              {{ label }}
            </option>
          </select>
          <button
            type="submit"
            class="inline-flex items-center justify-center gap-1.5 rounded-xl bg-teal-700 px-4 py-2 text-sm font-semibold text-white sm:col-span-2"
          >
            <Plus class="h-4 w-4" />
            Ajouter à l'équipe
          </button>
        </form>
      </section>

      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 class="mb-3 text-lg font-bold text-slate-900">Équipe ({{ membres.length }})</h2>
        <div class="divide-y divide-slate-100">
          <div v-for="m in membres" :key="m.membre_id" class="flex flex-wrap items-center justify-between gap-2 py-3">
            <div>
              <div class="flex items-center gap-2">
                <span class="font-bold text-slate-900">{{ m.nom }}</span>
                <span class="text-xs text-slate-500">@{{ m.identifiant }}</span>
                <span v-if="!m.actif" class="rounded bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-700">
                  Désactivé
                </span>
              </div>
            </div>

            <div class="flex items-center gap-2">
              <select
                :value="m.role"
                class="rounded-xl border border-slate-300 px-2.5 py-1.5 text-xs font-semibold"
                @change="changeRole(m, $event)"
              >
                <option v-for="(label, key) in ROLE_LABELS" :key="key" :value="key">{{ label }}</option>
              </select>

              <button
                type="button"
                title="Révoquer les sessions mobiles"
                class="rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-100"
                @click="revoquerSessions(m)"
              >
                <KeyRound class="h-4 w-4" />
              </button>

              <button
                type="button"
                :title="m.actif ? 'Désactiver' : 'Réactiver'"
                class="rounded-xl border border-slate-200 p-2"
                :class="m.actif ? 'text-rose-600 hover:bg-rose-50' : 'text-emerald-600 hover:bg-emerald-50'"
                @click="toggleActif(m)"
              >
                <UserX v-if="m.actif" class="h-4 w-4" />
                <UserCheck v-else class="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  </AppShell>
</template>
