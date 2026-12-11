<script setup lang="ts">
import { Building2, Plus, Settings } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { useAuthStore } from '../stores/auth'
import { useMenageStore } from '../stores/menage'
import type { Hotel } from '../types/api'
import { ROLE_LABELS } from '../utils/labels'

const auth = useAuthStore()
const menage = useMenageStore()

const hotelForm = ref({
  nom: '',
  fuseau_horaire: 'Europe/Paris',
  controle_gouvernante_obligatoire: true,
  afficher_nom_client: false,
})
const saving = ref(false)

const superHotels = ref<Hotel[]>([])
const newHotel = ref({
  nom: '',
  slug: '',
  fuseau_horaire: 'Europe/Paris',
  controle_gouvernante_obligatoire: true,
  afficher_nom_client: false,
})

async function loadParametres() {
  if (auth.hotel) {
    const h = await api.getHotelParametres()
    hotelForm.value = {
      nom: h.nom,
      fuseau_horaire: h.fuseau_horaire,
      controle_gouvernante_obligatoire: h.controle_gouvernante_obligatoire,
      afficher_nom_client: h.afficher_nom_client,
    }
  }
  if (auth.isSuperAdmin) {
    superHotels.value = await api.listSuperAdminHotels()
  }
}

async function saveHotel() {
  saving.value = true
  try {
    const updated = await api.updateHotelParametres(hotelForm.value)
    await auth.refreshHotel(updated)
    menage.showToast('Paramètres hôtel enregistrés', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur sauvegarde', 'error')
  } finally {
    saving.value = false
  }
}

async function createHotel() {
  try {
    await api.createSuperAdminHotel(newHotel.value)
    newHotel.value = {
      nom: '',
      slug: '',
      fuseau_horaire: 'Europe/Paris',
      controle_gouvernante_obligatoire: true,
      afficher_nom_client: false,
    }
    await auth.fetchMe()
    await loadParametres()
    menage.showToast('Hôtel créé', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur création hôtel', 'error')
  }
}

onMounted(loadParametres)
</script>

<template>
  <AppShell>
    <div class="space-y-6">
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h1 class="mb-2 text-lg font-bold text-slate-900">Mon compte</h1>
        <p class="text-sm text-slate-700">
          Connecté en tant que <strong>{{ auth.user?.nom }}</strong> (@{{ auth.user?.identifiant }})
          <span v-if="auth.role">· {{ ROLE_LABELS[auth.role] }}</span>
        </p>
      </section>

      <section v-if="auth.isManager && auth.hotel" class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 class="mb-3 flex items-center gap-2 text-lg font-bold text-slate-900">
          <Settings class="h-5 w-5 text-teal-700" />
          Paramètres de {{ auth.hotel.nom }}
        </h2>

        <form class="space-y-4" @submit.prevent="saveHotel">
          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Nom de l'établissement</label>
              <input v-model="hotelForm.nom" type="text" required class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Fuseau horaire</label>
              <input v-model="hotelForm.fuseau_horaire" type="text" required class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          <label class="flex items-start gap-2.5 rounded-xl border border-slate-200 p-3 text-sm">
            <input
              v-model="hotelForm.controle_gouvernante_obligatoire"
              type="checkbox"
              class="mt-0.5 h-4 w-4 accent-teal-700"
            />
            <span>
              <strong class="block text-slate-900">Contrôle gouvernante obligatoire</strong>
              <span class="text-xs text-slate-500">
                Activé : les femmes de ménage passent les chambres en « À contrôler ». Désactivé : elles peuvent valider « Prête » directement.
              </span>
            </span>
          </label>

          <label class="flex items-start gap-2.5 rounded-xl border border-slate-200 p-3 text-sm">
            <input v-model="hotelForm.afficher_nom_client" type="checkbox" class="mt-0.5 h-4 w-4 accent-teal-700" />
            <span>
              <strong class="block text-slate-900">Afficher le nom client à toute l'équipe</strong>
              <span class="text-xs text-slate-500">
                Désactivé par défaut (RGPD) : seules les gouvernantes et administrateurs voient le nom client.
              </span>
            </span>
          </label>

          <button
            type="submit"
            :disabled="saving"
            class="rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {{ saving ? 'Enregistrement…' : 'Enregistrer les paramètres' }}
          </button>
        </form>
      </section>

      <!-- Section Super-admin -->
      <section v-if="auth.isSuperAdmin" class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 class="mb-3 flex items-center gap-2 text-lg font-bold text-slate-900">
          <Building2 class="h-5 w-5 text-teal-700" />
          Super-admin — Hôtels ({{ superHotels.length }})
        </h2>

        <form class="mb-4 grid gap-2 sm:grid-cols-3" @submit.prevent="createHotel">
          <input
            v-model="newHotel.nom"
            type="text"
            required
            placeholder="Nom hôtel"
            class="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="newHotel.slug"
            type="text"
            required
            pattern="[a-z0-9-]+"
            placeholder="slug-hotel"
            class="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            class="inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
          >
            <Plus class="h-4 w-4" />
            Créer hôtel
          </button>
        </form>

        <div class="divide-y divide-slate-100 text-sm">
          <div v-for="h in superHotels" :key="h.id" class="flex items-center justify-between py-2">
            <div>
              <span class="font-bold text-slate-900">{{ h.nom }}</span>
              <span class="ml-2 text-xs text-slate-500">({{ h.slug }})</span>
            </div>
            <span class="text-xs text-slate-500">
              Contrôle : {{ h.controle_gouvernante_obligatoire ? 'ON' : 'OFF' }}
            </span>
          </div>
        </div>
      </section>
    </div>
  </AppShell>
</template>
