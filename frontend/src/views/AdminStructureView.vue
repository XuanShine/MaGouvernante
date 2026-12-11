<script setup lang="ts">
import { Archive, Pencil, Plus, Trash2 } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { useMenageStore } from '../stores/menage'
import type { Chambre, Etage } from '../types/api'

const menage = useMenageStore()

const etages = ref<Etage[]>([])
const chambres = ref<Chambre[]>([])
const loading = ref(false)

const newEtage = ref({ numero: 0, libelle: '', ordre: 0 })
const editingChambre = ref<Chambre | null>(null)
const showChambreModal = ref(false)
const chambreForm = ref({
  etage_id: '' as string | number,
  nom: '',
  position: 0,
  type_chambre: '',
  configuration_lits: '',
  capacite_personnes: '' as string | number,
  equipements_text: '',
  notes_permanentes: '',
  duree_estimee_recouche_min: '' as string | number,
  duree_estimee_depart_min: '' as string | number,
  hors_service: false,
})

async function loadData() {
  loading.value = true
  try {
    const [e, c] = await Promise.all([api.listEtages(), api.listChambres()])
    etages.value = e
    chambres.value = c
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur chargement structure', 'error')
  } finally {
    loading.value = false
  }
}

async function addEtage() {
  if (!newEtage.value.libelle.trim()) return
  try {
    await api.createEtage({
      numero: Number(newEtage.value.numero),
      libelle: newEtage.value.libelle,
      ordre: Number(newEtage.value.ordre),
    })
    newEtage.value = { numero: etages.value.length, libelle: '', ordre: etages.value.length }
    await loadData()
    menage.showToast('Étage créé', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur création étage', 'error')
  }
}

async function removeEtage(etageId: number) {
  try {
    await api.deleteEtage(etageId)
    await loadData()
    menage.showToast('Étage supprimé', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Suppression impossible', 'error')
  }
}

function openCreateChambre() {
  editingChambre.value = null
  chambreForm.value = {
    etage_id: etages.value[0]?.id ?? '',
    nom: '',
    position: chambres.value.length + 1,
    type_chambre: '',
    configuration_lits: '',
    capacite_personnes: 2,
    equipements_text: '',
    notes_permanentes: '',
    duree_estimee_recouche_min: 15,
    duree_estimee_depart_min: 30,
    hors_service: false,
  }
  showChambreModal.value = true
}

function openEditChambre(c: Chambre) {
  editingChambre.value = c
  chambreForm.value = {
    etage_id: c.etage_id,
    nom: c.nom,
    position: c.position,
    type_chambre: c.type_chambre ?? '',
    configuration_lits: c.configuration_lits ?? '',
    capacite_personnes: c.capacite_personnes ?? '',
    equipements_text: c.equipements.join(', '),
    notes_permanentes: c.notes_permanentes,
    duree_estimee_recouche_min: c.duree_estimee_recouche_min ?? '',
    duree_estimee_depart_min: c.duree_estimee_depart_min ?? '',
    hors_service: c.hors_service,
  }
  showChambreModal.value = true
}

async function saveChambre() {
  const payload = {
    etage_id: Number(chambreForm.value.etage_id),
    nom: chambreForm.value.nom.trim(),
    position: Number(chambreForm.value.position),
    type_chambre: chambreForm.value.type_chambre.trim() || null,
    configuration_lits: chambreForm.value.configuration_lits.trim() || null,
    capacite_personnes:
      chambreForm.value.capacite_personnes === '' ? null : Number(chambreForm.value.capacite_personnes),
    equipements: chambreForm.value.equipements_text
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
    notes_permanentes: chambreForm.value.notes_permanentes,
    duree_estimee_recouche_min:
      chambreForm.value.duree_estimee_recouche_min === ''
        ? null
        : Number(chambreForm.value.duree_estimee_recouche_min),
    duree_estimee_depart_min:
      chambreForm.value.duree_estimee_depart_min === ''
        ? null
        : Number(chambreForm.value.duree_estimee_depart_min),
    hors_service: chambreForm.value.hors_service,
  }
  try {
    if (editingChambre.value) {
      await api.updateChambre(editingChambre.value.id, payload)
      menage.showToast('Chambre mise à jour', 'success')
    } else {
      await api.createChambre(payload)
      menage.showToast('Chambre créée', 'success')
    }
    showChambreModal.value = false
    await loadData()
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur sauvegarde chambre', 'error')
  }
}

async function archiveChambre(c: Chambre) {
  try {
    await api.archiveChambre(c.id)
    await loadData()
    menage.showToast(`Chambre ${c.nom} archivée`, 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur archivage', 'error')
  }
}

function etageLibelle(etageId: number): string {
  return etages.value.find((e) => e.id === etageId)?.libelle ?? `Étage #${etageId}`
}

onMounted(loadData)
</script>

<template>
  <AppShell>
    <div class="space-y-6">
      <!-- Étages -->
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h1 class="mb-3 text-lg font-bold text-slate-900">Étages</h1>

        <form class="mb-4 flex flex-wrap gap-2" @submit.prevent="addEtage">
          <input
            v-model="newEtage.numero"
            type="number"
            placeholder="N°"
            class="w-20 rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="newEtage.libelle"
            type="text"
            required
            placeholder="Libellé (ex. 3e étage)"
            class="min-w-[160px] flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            v-model="newEtage.ordre"
            type="number"
            placeholder="Ordre"
            class="w-20 rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <button type="submit" class="inline-flex items-center gap-1 rounded-xl bg-teal-700 px-4 py-2 text-sm font-semibold text-white">
            <Plus class="h-4 w-4" />
            Ajouter
          </button>
        </form>

        <div class="divide-y divide-slate-100">
          <div v-for="e in etages" :key="e.id" class="flex items-center justify-between py-2 text-sm">
            <div>
              <span class="font-semibold text-slate-900">{{ e.libelle }}</span>
              <span class="ml-2 text-xs text-slate-500">N° {{ e.numero }} · ordre {{ e.ordre }}</span>
            </div>
            <button type="button" class="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" @click="removeEtage(e.id)">
              <Trash2 class="h-4 w-4" />
            </button>
          </div>
        </div>
      </section>

      <!-- Chambres -->
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div class="mb-3 flex items-center justify-between">
          <h2 class="text-lg font-bold text-slate-900">Chambres ({{ chambres.length }})</h2>
          <button
            type="button"
            :disabled="etages.length === 0"
            class="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-bold text-white disabled:opacity-50"
            @click="openCreateChambre"
          >
            <Plus class="h-4 w-4" />
            Nouvelle chambre
          </button>
        </div>

        <div class="divide-y divide-slate-100">
          <div v-for="c in chambres" :key="c.id" class="flex items-center justify-between gap-2 py-3">
            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <span class="font-bold text-slate-900">Ch. {{ c.nom }}</span>
                <span class="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{{ etageLibelle(c.etage_id) }}</span>
                <span v-if="c.hors_service" class="rounded bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-700">
                  Hors service
                </span>
              </div>
              <p class="truncate text-xs text-slate-500">
                {{ c.type_chambre || 'Type non renseigné' }}
                <span v-if="c.configuration_lits">· {{ c.configuration_lits }}</span>
                <span v-if="c.equipements.length">· {{ c.equipements.join(', ') }}</span>
              </p>
            </div>
            <div class="flex shrink-0 items-center gap-1">
              <button type="button" class="rounded-lg p-2 text-slate-500 hover:bg-slate-100" @click="openEditChambre(c)">
                <Pencil class="h-4 w-4" />
              </button>
              <button type="button" class="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600" @click="archiveChambre(c)">
                <Archive class="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>

    <!-- Modal chambre -->
    <div
      v-if="showChambreModal"
      class="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 sm:items-center sm:p-4"
      @click.self="showChambreModal = false"
    >
      <div class="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-5 sm:rounded-2xl">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-lg font-bold">{{ editingChambre ? `Chambre ${editingChambre.nom}` : 'Nouvelle chambre' }}</h3>
          <button type="button" class="text-sm font-semibold text-slate-500" @click="showChambreModal = false">Fermer</button>
        </div>

        <form class="space-y-3" @submit.prevent="saveChambre">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Étage</label>
              <select v-model="chambreForm.etage_id" required class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                <option v-for="e in etages" :key="e.id" :value="e.id">{{ e.libelle }}</option>
              </select>
            </div>
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Nom / Numéro</label>
              <input v-model="chambreForm.nom" type="text" required class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Type de chambre</label>
              <input v-model="chambreForm.type_chambre" type="text" placeholder="Double Supérieure" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Lits</label>
              <input v-model="chambreForm.configuration_lits" type="text" placeholder="1 lit 160" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Capacité</label>
              <input v-model="chambreForm.capacite_personnes" type="number" min="1" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Recouche (min)</label>
              <input v-model="chambreForm.duree_estimee_recouche_min" type="number" min="1" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Départ (min)</label>
              <input v-model="chambreForm.duree_estimee_depart_min" type="number" min="1" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Équipements (séparés par virgule)</label>
            <input v-model="chambreForm.equipements_text" type="text" placeholder="baignoire, balcon, coffre" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Notes permanentes</label>
            <textarea v-model="chambreForm.notes_permanentes" rows="2" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <label class="flex items-center gap-2 text-xs font-semibold text-slate-700">
            <input v-model="chambreForm.hors_service" type="checkbox" class="h-4 w-4 accent-rose-600" />
            Chambre hors service (maintenance)
          </label>

          <button type="submit" class="w-full rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-bold text-white">
            Enregistrer
          </button>
        </form>
      </div>
    </div>
  </AppShell>
</template>
