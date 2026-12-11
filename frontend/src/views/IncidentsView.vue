<script setup lang="ts">
import { AlertTriangle, Camera, CheckCircle2, Plus } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { useAuthStore } from '../stores/auth'
import { useMenageStore } from '../stores/menage'
import type {
  CategorieIncident,
  Chambre,
  GraviteIncident,
  Incident,
  StatutIncident,
} from '../types/api'
import {
  CATEGORIE_INCIDENT_LABELS,
  GRAVITE_BADGES,
  GRAVITE_LABELS,
  STATUT_INCIDENT_LABELS,
  formatDateHeure,
} from '../utils/labels'

const auth = useAuthStore()
const menage = useMenageStore()
const router = useRouter()

const incidents = ref<Incident[]>([])
const chambres = ref<Chambre[]>([])
const loading = ref(false)
const filterStatut = ref<StatutIncident | ''>('ouvert')
const filterGravite = ref<GraviteIncident | ''>('')

const showCreate = ref(false)
const creating = ref(false)
const photos = ref<File[]>([])
const form = ref({
  chambre_id: '' as string | number,
  categorie: 'autre' as CategorieIncident,
  gravite: 'mineur' as GraviteIncident,
  titre: '',
  description: '',
  bloquer_chambre: false,
})

const canManage = () => auth.isManager || auth.role === 'maintenance'

async function loadData() {
  loading.value = true
  try {
    const [incData, chData] = await Promise.all([
      api.listIncidents({
        statut: filterStatut.value || undefined,
        gravite: filterGravite.value || undefined,
      }),
      chambres.value.length > 0 ? Promise.resolve(chambres.value) : api.listChambres(),
    ])
    incidents.value = incData
    chambres.value = chData
    if (!form.value.chambre_id && chData.length > 0) {
      form.value.chambre_id = chData[0].id
    }
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur chargement incidents', 'error')
  } finally {
    loading.value = false
  }
}

async function submitCreate() {
  if (!form.value.chambre_id || !form.value.titre.trim()) return
  creating.value = true
  try {
    await menage.createIncident(
      {
        chambre_id: Number(form.value.chambre_id),
        categorie: form.value.categorie,
        gravite: form.value.gravite,
        titre: form.value.titre,
        description: form.value.description,
        bloquer_chambre: form.value.bloquer_chambre,
      },
      photos.value,
    )
    showCreate.value = false
    form.value.titre = ''
    form.value.description = ''
    form.value.bloquer_chambre = false
    photos.value = []
    await loadData()
    menage.showToast('Incident enregistré', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur création incident', 'error')
  } finally {
    creating.value = false
  }
}

async function resolveIncident(inc: Incident) {
  try {
    await api.updateIncident(inc.id, {
      statut: 'resolu',
      debloquer_chambre: inc.bloquer_chambre,
    })
    await loadData()
    menage.showToast('Incident résolu', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur résolution', 'error')
  }
}

async function markInProgress(inc: Incident) {
  try {
    await api.updateIncident(inc.id, { statut: 'en_cours' })
    await loadData()
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur mise à jour', 'error')
  }
}

function onSelectFiles(evt: Event) {
  const input = evt.target as HTMLInputElement
  photos.value = input.files ? Array.from(input.files) : []
}

onMounted(loadData)
</script>

<template>
  <AppShell>
    <div class="mb-4 flex flex-wrap items-center justify-between gap-2">
      <h1 class="text-xl font-bold text-slate-900">Incidents & Maintenance</h1>
      <button
        type="button"
        class="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-rose-700"
        @click="showCreate = true"
      >
        <Plus class="h-4 w-4" />
        Nouveau signalement
      </button>
    </div>

    <div class="mb-4 flex flex-wrap gap-2">
      <select
        v-model="filterStatut"
        class="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold"
        @change="loadData"
      >
        <option value="">Tous statuts</option>
        <option v-for="(label, key) in STATUT_INCIDENT_LABELS" :key="key" :value="key">{{ label }}</option>
      </select>

      <select
        v-model="filterGravite"
        class="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold"
        @change="loadData"
      >
        <option value="">Toutes gravités</option>
        <option v-for="(label, key) in GRAVITE_LABELS" :key="key" :value="key">{{ label }}</option>
      </select>
    </div>

    <div v-if="loading" class="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
      Chargement…
    </div>

    <div v-else-if="incidents.length === 0" class="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
      Aucun incident trouvé pour ces filtres.
    </div>

    <div v-else class="space-y-3">
      <article
        v-for="inc in incidents"
        :key="inc.id"
        class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
      >
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div class="flex flex-wrap items-center gap-2">
              <button
                type="button"
                class="rounded-lg bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-800 hover:bg-slate-200"
                @click="router.push({ name: 'room-detail', params: { id: inc.chambre_id } })"
              >
                Ch. {{ inc.chambre_nom }}
              </button>
              <span class="rounded-full border px-2 py-0.5 text-[11px] font-semibold" :class="GRAVITE_BADGES[inc.gravite]">
                {{ GRAVITE_LABELS[inc.gravite] }}
              </span>
              <span class="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                {{ STATUT_INCIDENT_LABELS[inc.statut] }}
              </span>
              <span v-if="inc.bloquer_chambre" class="rounded-full bg-rose-600 px-2 py-0.5 text-[11px] font-bold text-white">
                Chambre bloquée
              </span>
            </div>
            <h2 class="mt-2 text-base font-bold text-slate-900">{{ inc.titre }}</h2>
            <p class="text-xs text-slate-500">
              {{ CATEGORIE_INCIDENT_LABELS[inc.categorie] }}
              <span v-if="inc.signale_par_nom">· signalé par {{ inc.signale_par_nom }}</span>
              · {{ formatDateHeure(inc.cree_le) }}
            </p>
            <p v-if="inc.description" class="mt-2 text-sm text-slate-700">{{ inc.description }}</p>
          </div>

          <div v-if="canManage() && (inc.statut === 'ouvert' || inc.statut === 'en_cours')" class="flex gap-2">
            <button
              v-if="inc.statut === 'ouvert'"
              type="button"
              class="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700"
              @click="markInProgress(inc)"
            >
              Prendre en charge
            </button>
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
              @click="resolveIncident(inc)"
            >
              <CheckCircle2 class="h-3.5 w-3.5" />
              Résoudre
            </button>
          </div>
        </div>

        <div v-if="inc.photos.length > 0" class="mt-3 flex flex-wrap gap-2">
          <a v-for="p in inc.photos" :key="p.id" :href="p.url" target="_blank" rel="noopener">
            <img :src="p.url" alt="Photo incident" class="h-24 w-24 rounded-xl border border-slate-200 object-cover" />
          </a>
        </div>
      </article>
    </div>

    <!-- Modal création -->
    <div
      v-if="showCreate"
      class="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 sm:items-center sm:p-4"
      @click.self="showCreate = false"
    >
      <div class="max-h-[90vh] w-full max-w-md overflow-y-auto rounded-t-2xl bg-white p-5 sm:rounded-2xl">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="flex items-center gap-2 text-lg font-bold">
            <AlertTriangle class="h-5 w-5 text-rose-600" />
            Nouvel incident
          </h3>
          <button type="button" class="text-sm font-semibold text-slate-500" @click="showCreate = false">Fermer</button>
        </div>

        <form class="space-y-3" @submit.prevent="submitCreate">
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Chambre</label>
            <select v-model="form.chambre_id" required class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
              <option v-for="c in chambres" :key="c.id" :value="c.id">Chambre {{ c.nom }}</option>
            </select>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Catégorie</label>
              <select v-model="form.categorie" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                <option v-for="(label, key) in CATEGORIE_INCIDENT_LABELS" :key="key" :value="key">{{ label }}</option>
              </select>
            </div>
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Gravité</label>
              <select v-model="form.gravite" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                <option v-for="(label, key) in GRAVITE_LABELS" :key="key" :value="key">{{ label }}</option>
              </select>
            </div>
          </div>

          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Titre</label>
            <input v-model="form.titre" type="text" required class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Description</label>
            <textarea v-model="form.description" rows="2" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <label class="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-900">
            <input v-model="form.bloquer_chambre" type="checkbox" class="h-4 w-4 accent-rose-600" />
            Bloquer la chambre (hors service)
          </label>

          <div>
            <label class="mb-1 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
              <Camera class="h-4 w-4" />
              Photos
            </label>
            <input type="file" accept="image/*" capture="environment" multiple class="text-xs" @change="onSelectFiles" />
          </div>

          <button
            type="submit"
            :disabled="creating"
            class="w-full rounded-xl bg-rose-600 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60"
          >
            {{ creating ? 'Envoi…' : 'Enregistrer' }}
          </button>
        </form>
      </div>
    </div>
  </AppShell>
</template>
