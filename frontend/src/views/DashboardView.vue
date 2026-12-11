<script setup lang="ts">
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Pencil,
  RefreshCw,
  Star,
  UserCheck,
} from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { useAuthStore } from '../stores/auth'
import { useMenageStore } from '../stores/menage'
import type { CategorieMenage, Etiquette, FicheChambre, StatutMenage } from '../types/api'
import {
  CATEGORIE_MENAGE_BADGES,
  CATEGORIE_MENAGE_LABELS,
  STATUT_BADGES,
  STATUT_LABELS,
} from '../utils/labels'

const auth = useAuthStore()
const menage = useMenageStore()
const router = useRouter()

const onlyMine = ref(auth.role === 'femme_de_menage')
const filterEtageId = ref<number | 'all'>('all')
const filterStatut = ref<StatutMenage | 'all'>('all')

const editingFiche = ref<FicheChambre | null>(null)
const editSaving = ref(false)
const editForm = ref({
  categorie: 'libre' as CategorieMenage,
  depart_fait: false,
  arrivee_faite: false,
  heure_check_out: '',
  heure_check_in: '',
  adultes: '' as string | number,
  enfants: '' as string | number,
  nom_client: '',
  consignes_reception: '',
  prioritaire: false,
  assignee_user_id: '' as string | number,
  etiquettes_text: '',
})

const filteredEtages = computed(() => {
  const prog = menage.programme
  if (!prog) return []
  return prog.etages
    .filter((e) => filterEtageId.value === 'all' || e.etage_id === filterEtageId.value)
    .map((e) => {
      const chambres = e.chambres.filter((c) => {
        if (onlyMine.value && auth.user && c.assignee_user_id !== auth.user.id) return false
        if (filterStatut.value !== 'all' && c.statut_menage !== filterStatut.value) return false
        return true
      })
      return { ...e, chambres }
    })
    .filter((e) => e.chambres.length > 0)
})

function openDetail(chambreId: number) {
  void router.push({
    name: 'room-detail',
    params: { id: chambreId },
    query: { date: menage.selectedDate },
  })
}

function openEditModal(fiche: FicheChambre) {
  editingFiche.value = fiche
  editForm.value = {
    categorie: fiche.categorie,
    depart_fait: fiche.depart_fait,
    arrivee_faite: fiche.arrivee_faite,
    heure_check_out: fiche.heure_check_out ?? '',
    heure_check_in: fiche.heure_check_in ?? '',
    adultes: fiche.adultes ?? '',
    enfants: fiche.enfants ?? '',
    nom_client: fiche.nom_client ?? '',
    consignes_reception: fiche.consignes_reception,
    prioritaire: fiche.prioritaire,
    assignee_user_id: fiche.assignee_user_id ?? '',
    etiquettes_text: fiche.etiquettes.map((e) => e.nom).join(', '),
  }
}

async function saveEditModal() {
  if (!editingFiche.value) return
  editSaving.value = true
  try {
    const pmsLocked = menage.programme?.pilotage_pms_actif
    const payload: Record<string, unknown> = {
      assignee_user_id: editForm.value.assignee_user_id === '' ? null : Number(editForm.value.assignee_user_id),
    }
    if (!pmsLocked) {
      const etiquettes: Etiquette[] = editForm.value.etiquettes_text
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)
        .map((nom) => ({ nom, couleur: '#0f766e' }))
      Object.assign(payload, {
        categorie: editForm.value.categorie,
        depart_fait: editForm.value.depart_fait,
        arrivee_faite: editForm.value.arrivee_faite,
        heure_check_out: editForm.value.heure_check_out.trim() || null,
        heure_check_in: editForm.value.heure_check_in.trim() || null,
        adultes: editForm.value.adultes === '' ? null : Number(editForm.value.adultes),
        enfants: editForm.value.enfants === '' ? null : Number(editForm.value.enfants),
        nom_client: editForm.value.nom_client.trim() || null,
        consignes_reception: editForm.value.consignes_reception,
        prioritaire: editForm.value.prioritaire,
        etiquettes,
      })
    }
    await api.updateFicheProgramme(editingFiche.value.chambre_id, payload, menage.selectedDate)
    editingFiche.value = null
    await menage.loadProgramme()
    menage.showToast('Fiche mise à jour', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur lors de la mise à jour', 'error')
  } finally {
    editSaving.value = false
  }
}

async function assignFloor(etageId: number, evt: Event) {
  const select = evt.target as HTMLSelectElement
  const raw = select.value
  if (raw === '__skip__') return
  const assigneeUserId = raw === '' ? null : Number(raw)
  try {
    await api.affecterEnMasse({
      date_jour: menage.selectedDate,
      etage_id: etageId,
      assignee_user_id: assigneeUserId,
    })
    select.value = '__skip__'
    await menage.loadProgramme()
    menage.showToast('Étage affecté', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur affectation', 'error')
  }
}

async function onDateChange(evt: Event) {
  const val = (evt.target as HTMLInputElement).value
  if (val) {
    await menage.loadProgramme(val)
  }
}

onMounted(async () => {
  await menage.loadProgramme()
  menage.startSse()
})

onBeforeUnmount(() => {
  menage.stopSse()
})
</script>

<template>
  <AppShell>
    <!-- Date + Refresh -->
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <input
          type="date"
          :value="menage.selectedDate"
          class="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800"
          @change="onDateChange"
        />
        <span
          v-if="menage.fromCache"
          class="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800"
        >
          Cache local
        </span>
      </div>

      <button
        type="button"
        class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        @click="menage.loadProgramme()"
      >
        <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': menage.loading }" />
        Actualiser
      </button>
    </div>

    <!-- Resume KPIs -->
    <div v-if="menage.programme" class="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-5">
      <button
        type="button"
        class="rounded-xl border p-2.5 text-left transition"
        :class="filterStatut === 'a_faire' ? 'border-amber-500 bg-amber-50' : 'border-slate-200 bg-white'"
        @click="filterStatut = filterStatut === 'a_faire' ? 'all' : 'a_faire'"
      >
        <div class="text-xs font-medium text-slate-500">À faire</div>
        <div class="mt-0.5 text-xl font-bold text-amber-700">{{ menage.programme.resume.a_faire }}</div>
      </button>

      <button
        type="button"
        class="rounded-xl border p-2.5 text-left transition"
        :class="filterStatut === 'en_cours' ? 'border-sky-500 bg-sky-50' : 'border-slate-200 bg-white'"
        @click="filterStatut = filterStatut === 'en_cours' ? 'all' : 'en_cours'"
      >
        <div class="text-xs font-medium text-slate-500">En cours</div>
        <div class="mt-0.5 text-xl font-bold text-sky-700">{{ menage.programme.resume.en_cours }}</div>
      </button>

      <button
        type="button"
        class="rounded-xl border p-2.5 text-left transition"
        :class="filterStatut === 'a_controler' ? 'border-violet-500 bg-violet-50' : 'border-slate-200 bg-white'"
        @click="filterStatut = filterStatut === 'a_controler' ? 'all' : 'a_controler'"
      >
        <div class="text-xs font-medium text-slate-500">À contrôler</div>
        <div class="mt-0.5 text-xl font-bold text-violet-700">{{ menage.programme.resume.a_controler }}</div>
      </button>

      <button
        type="button"
        class="rounded-xl border p-2.5 text-left transition"
        :class="filterStatut === 'prete' ? 'border-emerald-500 bg-emerald-50' : 'border-slate-200 bg-white'"
        @click="filterStatut = filterStatut === 'prete' ? 'all' : 'prete'"
      >
        <div class="text-xs font-medium text-slate-500">Prêtes</div>
        <div class="mt-0.5 text-xl font-bold text-emerald-700">
          {{ menage.programme.resume.pretes }}/{{ menage.programme.resume.total }}
        </div>
      </button>

      <RouterLink
        to="/incidents"
        class="col-span-2 rounded-xl border border-slate-200 bg-white p-2.5 text-left transition hover:border-rose-300 sm:col-span-1"
      >
        <div class="text-xs font-medium text-slate-500">Incidents ouverts</div>
        <div class="mt-0.5 flex items-center gap-1 text-xl font-bold text-rose-700">
          <AlertTriangle class="h-4 w-4" />
          {{ menage.programme.resume.incidents_ouverts }}
        </div>
      </RouterLink>
    </div>

    <!-- Filtres -->
    <div v-if="menage.programme" class="mb-4 flex flex-wrap items-center gap-2">
      <div class="inline-flex rounded-xl border border-slate-200 bg-white p-0.5 text-xs font-semibold">
        <button
          type="button"
          class="rounded-lg px-3 py-1.5"
          :class="onlyMine ? 'bg-teal-700 text-white' : 'text-slate-600'"
          @click="onlyMine = true"
        >
          Mes chambres
        </button>
        <button
          type="button"
          class="rounded-lg px-3 py-1.5"
          :class="!onlyMine ? 'bg-teal-700 text-white' : 'text-slate-600'"
          @click="onlyMine = false"
        >
          Toutes
        </button>
      </div>

      <select
        v-model="filterEtageId"
        class="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700"
      >
        <option value="all">Tous les étages</option>
        <option v-for="e in menage.programme.etages" :key="e.etage_id" :value="e.etage_id">
          {{ e.libelle }}
        </option>
      </select>

      <button
        v-if="filterStatut !== 'all'"
        type="button"
        class="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600"
        @click="filterStatut = 'all'"
      >
        Statut : {{ STATUT_LABELS[filterStatut] }} ✕
      </button>
    </div>

    <!-- Liste par étage -->
    <div v-if="filteredEtages.length === 0 && !menage.loading" class="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
      <p class="text-sm font-medium text-slate-600">Aucune chambre ne correspond aux filtres sélectionnés.</p>
      <button
        v-if="onlyMine"
        type="button"
        class="mt-3 rounded-xl bg-teal-700 px-4 py-2 text-xs font-semibold text-white"
        @click="onlyMine = false"
      >
        Afficher toutes les chambres
      </button>
    </div>

    <div class="space-y-6">
      <section v-for="etage in filteredEtages" :key="etage.etage_id">
        <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <h2 class="text-base font-bold text-slate-800">{{ etage.libelle }}</h2>
            <span class="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-700">
              {{ etage.nb_pretes }}/{{ etage.nb_total }} prêtes
            </span>
          </div>

          <select
            v-if="auth.isManager && menage.programme"
            value="__skip__"
            class="rounded-xl border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700"
            @change="assignFloor(etage.etage_id, $event)"
          >
            <option value="__skip__">Affecter l'étage…</option>
            <option value="">Retirer l'affectation</option>
            <option v-for="a in menage.programme.assignees" :key="a.user_id" :value="a.user_id">
              {{ a.nom }}
            </option>
          </select>
        </div>

        <div class="grid gap-2.5 sm:grid-cols-2">
          <div
            v-for="ch in etage.chambres"
            :key="ch.chambre_id"
            class="group relative cursor-pointer rounded-2xl border border-slate-200 bg-white p-3.5 shadow-xs transition active:scale-[0.99] hover:border-teal-400"
            @click="openDetail(ch.chambre_id)"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="min-w-0">
                <div class="flex items-center gap-2">
                  <span class="text-lg font-extrabold text-slate-900">Ch. {{ ch.chambre_nom }}</span>
                  <Star v-if="ch.prioritaire" class="h-4 w-4 fill-amber-400 text-amber-500" />
                  <span
                    class="rounded-full border px-2 py-0.5 text-[11px] font-semibold"
                    :class="CATEGORIE_MENAGE_BADGES[ch.categorie]"
                  >
                    {{ CATEGORIE_MENAGE_LABELS[ch.categorie] }}
                  </span>
                </div>
                <p v-if="ch.type_chambre" class="text-xs text-slate-500">
                  {{ ch.type_chambre }}
                  <span v-if="ch.configuration_lits">· {{ ch.configuration_lits }}</span>
                </p>
              </div>

              <div class="flex items-center gap-1.5">
                <button
                  v-if="auth.isManager"
                  type="button"
                  title="Modifier la fiche du jour"
                  class="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                  @click.stop="openEditModal(ch)"
                >
                  <Pencil class="h-4 w-4" />
                </button>
                <span
                  class="rounded-full border px-2.5 py-1 text-xs font-bold"
                  :class="STATUT_BADGES[ch.statut_menage]"
                >
                  {{ STATUT_LABELS[ch.statut_menage] }}
                </span>
              </div>
            </div>

            <!-- Indicateurs terrain -->
            <div class="mt-2.5 flex flex-wrap items-center gap-1.5 text-xs">
              <span
                v-if="ch.depart_fait"
                class="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700"
              >
                <CheckCircle2 class="h-3.5 w-3.5" />
                Client parti
              </span>
              <span
                v-if="ch.heure_check_out"
                class="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2 py-0.5 text-slate-700"
              >
                <Clock class="h-3 w-3" />
                Dép. {{ ch.heure_check_out }}
              </span>
              <span
                v-if="ch.heure_check_in"
                class="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2 py-0.5 text-slate-700"
              >
                <Clock class="h-3 w-3" />
                Arr. {{ ch.heure_check_in }}
              </span>
              <span
                v-if="ch.assignee_nom"
                class="inline-flex items-center gap-1 rounded-lg bg-teal-50 px-2 py-0.5 font-medium text-teal-800"
              >
                <UserCheck class="h-3 w-3" />
                {{ ch.assignee_nom }}
              </span>
              <span
                v-if="ch.incidents_ouverts_count > 0"
                class="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2 py-0.5 font-semibold text-rose-700"
              >
                <AlertTriangle class="h-3 w-3" />
                {{ ch.incidents_ouverts_count }} incident(s)
              </span>
            </div>

            <!-- Étiquettes & Consignes -->
            <div v-if="ch.etiquettes.length > 0" class="mt-2 flex flex-wrap gap-1">
              <span
                v-for="tag in ch.etiquettes"
                :key="tag.nom"
                class="rounded-md px-2 py-0.5 text-[11px] font-semibold text-white"
                :style="{ backgroundColor: tag.couleur || '#0f766e' }"
              >
                {{ tag.nom }}
              </span>
            </div>
            <p v-if="ch.consignes_reception" class="mt-2 line-clamp-2 text-xs text-slate-600">
              {{ ch.consignes_reception }}
            </p>
          </div>
        </div>
      </section>
    </div>

    <!-- Modal édition programme gouvernante/admin -->
    <div
      v-if="editingFiche"
      class="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-0 sm:items-center sm:p-4"
      @click.self="editingFiche = null"
    >
      <div class="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-5 sm:rounded-2xl">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-lg font-bold">Programme — Chambre {{ editingFiche.chambre_nom }}</h3>
          <button type="button" class="text-sm font-semibold text-slate-500" @click="editingFiche = null">
            Fermer
          </button>
        </div>

        <p
          v-if="menage.programme?.pilotage_pms_actif"
          class="mb-3 rounded-xl bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800"
        >
          Programme piloté par le PMS : seule l'affectation est modifiable ici.
        </p>

        <form class="space-y-3" @submit.prevent="saveEditModal">
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Femme de ménage affectée</label>
            <select
              v-model="editForm.assignee_user_id"
              class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Non affectée</option>
              <option v-for="a in menage.programme?.assignees || []" :key="a.user_id" :value="a.user_id">
                {{ a.nom }}
              </option>
            </select>
          </div>

          <template v-if="!menage.programme?.pilotage_pms_actif">
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label class="mb-1 block text-xs font-semibold text-slate-700">Catégorie</label>
                <select
                  v-model="editForm.categorie"
                  class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option v-for="(label, key) in CATEGORIE_MENAGE_LABELS" :key="key" :value="key">
                    {{ label }}
                  </option>
                </select>
              </div>
              <div class="flex items-end gap-4 pb-2">
                <label class="inline-flex items-center gap-1.5 text-xs font-semibold">
                  <input v-model="editForm.prioritaire" type="checkbox" class="h-4 w-4 accent-teal-700" />
                  Prioritaire
                </label>
              </div>
            </div>

            <div class="flex gap-4">
              <label class="inline-flex items-center gap-1.5 text-xs font-semibold">
                <input v-model="editForm.depart_fait" type="checkbox" class="h-4 w-4 accent-teal-700" />
                Client parti
              </label>
              <label class="inline-flex items-center gap-1.5 text-xs font-semibold">
                <input v-model="editForm.arrivee_faite" type="checkbox" class="h-4 w-4 accent-teal-700" />
                Arrivée faite
              </label>
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div>
                <label class="mb-1 block text-xs font-semibold text-slate-700">Heure check-out</label>
                <input
                  v-model="editForm.heure_check_out"
                  type="text"
                  placeholder="11:00"
                  class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label class="mb-1 block text-xs font-semibold text-slate-700">Heure check-in</label>
                <input
                  v-model="editForm.heure_check_in"
                  type="text"
                  placeholder="15:00"
                  class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div class="grid grid-cols-3 gap-3">
              <div>
                <label class="mb-1 block text-xs font-semibold text-slate-700">Adultes</label>
                <input
                  v-model="editForm.adultes"
                  type="number"
                  min="0"
                  class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label class="mb-1 block text-xs font-semibold text-slate-700">Enfants</label>
                <input
                  v-model="editForm.enfants"
                  type="number"
                  min="0"
                  class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label class="mb-1 block text-xs font-semibold text-slate-700">Client</label>
                <input
                  v-model="editForm.nom_client"
                  type="text"
                  class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Étiquettes (séparées par virgule)</label>
              <input
                v-model="editForm.etiquettes_text"
                type="text"
                placeholder="Lit bébé, VIP"
                class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Consignes réception</label>
              <textarea
                v-model="editForm.consignes_reception"
                rows="2"
                class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </template>

          <button
            type="submit"
            :disabled="editSaving"
            class="w-full rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {{ editSaving ? 'Enregistrement…' : 'Enregistrer' }}
          </button>
        </form>
      </div>
    </div>
  </AppShell>
</template>
