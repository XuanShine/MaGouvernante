<script setup lang="ts">
import {
  AlertTriangle,
  ArrowLeft,
  BedDouble,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  History,
  Nfc,
  Star,
  Users,
} from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { cacheRoomDetail, getCachedProgramme, getCachedRoomDetail } from '../services/offline'
import { useAuthStore } from '../stores/auth'
import { useMenageStore } from '../stores/menage'
import type {
  CategorieIncident,
  ChambreDetail,
  GraviteIncident,
  StatutMenage,
} from '../types/api'
import {
  CATEGORIE_INCIDENT_LABELS,
  CATEGORIE_MENAGE_BADGES,
  CATEGORIE_MENAGE_LABELS,
  GRAVITE_BADGES,
  GRAVITE_LABELS,
  STATUT_BADGES,
  STATUT_LABELS,
  TYPE_ACTION_LABELS,
  formatDateHeure,
  todayLocalIso,
} from '../utils/labels'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const menage = useMenageStore()

const chambreId = computed(() => Number(route.params.id))
const dateJour = computed(() => (typeof route.query.date === 'string' ? route.query.date : menage.selectedDate || todayLocalIso()))
const viaNfc = computed(() => route.query.via_nfc === '1')
const tagToken = computed(() => (typeof route.query.token === 'string' ? route.query.token : null))

const detail = ref<ChambreDetail | null>(null)
const loading = ref(true)
const error = ref('')
const transitioning = ref(false)

const noteText = ref('')
const noteSaving = ref(false)
const showTechDetails = ref(false)

const showIncidentModal = ref(false)
const incidentSaving = ref(false)
const incidentPhotos = ref<File[]>([])
const incidentForm = ref({
  categorie: 'autre' as CategorieIncident,
  gravite: 'mineur' as GraviteIncident,
  titre: '',
  description: '',
  bloquer_chambre: false,
})

const secondaryTransitions = computed(() => {
  if (!detail.value) return []
  const primary = detail.value.fiche.action_principale?.cible
  return detail.value.fiche.transitions_autorisees.filter((s) => s !== primary)
})

async function buildFallbackDetailFromProgramme(): Promise<ChambreDetail | null> {
  if (!auth.hotel) return null
  const prog = await getCachedProgramme(auth.hotel.id, dateJour.value)
  if (!prog) return null
  for (const etage of prog.etages) {
    const fiche = etage.chambres.find((c) => c.chambre_id === chambreId.value)
    if (!fiche) continue
    return {
      chambre: {
        id: fiche.chambre_id,
        hotel_id: prog.hotel_id,
        etage_id: etage.etage_id,
        external_id: null,
        nom: fiche.chambre_nom,
        position: fiche.position,
        type_chambre: fiche.type_chambre,
        configuration_lits: fiche.configuration_lits,
        capacite_personnes: fiche.capacite_personnes,
        equipements: [],
        notes_permanentes: '',
        duree_estimee_recouche_min: null,
        duree_estimee_depart_min: null,
        statut_courant: fiche.statut_menage,
        hors_service: fiche.hors_service,
        statut_modifie_le: fiche.date_jour,
        active: true,
      },
      etage: {
        id: etage.etage_id,
        hotel_id: prog.hotel_id,
        numero: etage.numero,
        libelle: etage.libelle,
        ordre: etage.ordre,
      },
      fiche,
      incidents_ouverts: [],
      tags_nfc: [],
      historique: [],
    }
  }
  return null
}

async function loadDetail() {
  loading.value = true
  error.value = ''
  try {
    const data = await api.getChambreDetail(chambreId.value, dateJour.value)
    detail.value = data
    noteText.value = data.fiche.notes_menage
    if (auth.hotel) {
      await cacheRoomDetail(auth.hotel.id, data)
    }
  } catch (err) {
    if (err instanceof ApiError && err.isNetworkError && auth.hotel) {
      const cached =
        (await getCachedRoomDetail(auth.hotel.id, chambreId.value, dateJour.value)) ??
        (await buildFallbackDetailFromProgramme())
      if (cached) {
        detail.value = cached
        noteText.value = cached.fiche.notes_menage
        return
      }
    }
    error.value = err instanceof ApiError ? err.detail : 'Impossible de charger la chambre'
  } finally {
    loading.value = false
  }
}

async function doTransition(target: StatutMenage) {
  if (!detail.value) return
  transitioning.value = true
  try {
    const res = await menage.transitionRoom(chambreId.value, target, {
      via_nfc: viaNfc.value,
      tag_token: tagToken.value,
      date: dateJour.value,
    })
    if (!res.queued) {
      await loadDetail()
      menage.showToast(`Statut : ${STATUT_LABELS[target]}`, 'success')
    } else if (auth.hotel) {
      const updated = await getCachedRoomDetail(auth.hotel.id, chambreId.value, dateJour.value)
      if (updated) detail.value = updated
    }
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Transition refusée', 'error')
  } finally {
    transitioning.value = false
  }
}

async function saveNote() {
  noteSaving.value = true
  try {
    const queued = await menage.updateNote(chambreId.value, noteText.value, dateJour.value)
    if (!queued) {
      await loadDetail()
      menage.showToast('Note ménage enregistrée', 'success')
    }
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur enregistrement note', 'error')
  } finally {
    noteSaving.value = false
  }
}

function onSelectPhotos(evt: Event) {
  const input = evt.target as HTMLInputElement
  incidentPhotos.value = input.files ? Array.from(input.files) : []
}

async function submitIncident() {
  if (!incidentForm.value.titre.trim()) return
  incidentSaving.value = true
  try {
    const res = await menage.createIncident(
      {
        chambre_id: chambreId.value,
        date_jour: dateJour.value,
        categorie: incidentForm.value.categorie,
        gravite: incidentForm.value.gravite,
        titre: incidentForm.value.titre,
        description: incidentForm.value.description,
        bloquer_chambre: incidentForm.value.bloquer_chambre,
      },
      incidentPhotos.value,
    )
    showIncidentModal.value = false
    incidentForm.value = {
      categorie: 'autre',
      gravite: 'mineur',
      titre: '',
      description: '',
      bloquer_chambre: false,
    }
    incidentPhotos.value = []
    if (!res.queued) {
      await loadDetail()
      menage.showToast('Incident signalé', 'success')
    } else if (auth.hotel) {
      const updated = await getCachedRoomDetail(auth.hotel.id, chambreId.value, dateJour.value)
      if (updated) detail.value = updated
    }
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur lors du signalement', 'error')
  } finally {
    incidentSaving.value = false
  }
}

async function resolveIncident(incidentId: number) {
  try {
    await api.updateIncident(incidentId, { statut: 'resolu', debloquer_chambre: true })
    await loadDetail()
    menage.showToast('Incident résolu', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Impossible de résoudre', 'error')
  }
}

const primaryBtnClass = computed(() => {
  const v = detail.value?.fiche.action_principale?.variante
  if (v === 'success') return 'bg-emerald-600 hover:bg-emerald-700 text-white'
  if (v === 'warning') return 'bg-violet-700 hover:bg-violet-800 text-white'
  if (v === 'secondary') return 'bg-slate-800 hover:bg-slate-900 text-white'
  return 'bg-teal-700 hover:bg-teal-800 text-white'
})

onMounted(loadDetail)
</script>

<template>
  <AppShell>
    <div class="mb-3 flex items-center justify-between">
      <button
        type="button"
        class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-sm font-semibold text-slate-700"
        @click="router.push({ name: 'dashboard' })"
      >
        <ArrowLeft class="h-4 w-4" />
        Retour
      </button>

      <span
        v-if="viaNfc"
        class="inline-flex items-center gap-1 rounded-full bg-teal-100 px-3 py-1 text-xs font-bold text-teal-800"
      >
        <Nfc class="h-3.5 w-3.5" />
        Ouvert via NFC
      </span>
    </div>

    <div v-if="loading" class="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
      Chargement de la fiche chambre…
    </div>

    <div v-else-if="error" class="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center text-sm font-medium text-rose-800">
      {{ error }}
    </div>

    <div v-else-if="detail" class="space-y-4">
      <!-- En-tête Chambre -->
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div class="flex items-center gap-2">
              <h1 class="text-2xl font-extrabold text-slate-900">Chambre {{ detail.chambre.nom }}</h1>
              <Star v-if="detail.fiche.prioritaire" class="h-5 w-5 fill-amber-400 text-amber-500" />
            </div>
            <p class="text-sm text-slate-500">
              {{ detail.etage.libelle }}
              <span v-if="detail.chambre.type_chambre">· {{ detail.chambre.type_chambre }}</span>
            </p>
          </div>

          <div class="flex flex-col items-end gap-1.5">
            <span
              class="rounded-full border px-3 py-1 text-sm font-bold"
              :class="STATUT_BADGES[detail.fiche.statut_menage]"
            >
              {{ STATUT_LABELS[detail.fiche.statut_menage] }}
            </span>
            <span
              class="rounded-full border px-2.5 py-0.5 text-xs font-semibold"
              :class="CATEGORIE_MENAGE_BADGES[detail.fiche.categorie]"
            >
              {{ CATEGORIE_MENAGE_LABELS[detail.fiche.categorie] }}
            </span>
          </div>
        </div>

        <div class="mt-3 flex flex-wrap gap-2 text-xs">
          <span
            v-if="detail.fiche.depart_fait"
            class="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-700"
          >
            <CheckCircle2 class="h-3.5 w-3.5" />
            Client parti
          </span>
          <span
            v-if="detail.fiche.heure_check_out"
            class="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-slate-700"
          >
            <Clock class="h-3.5 w-3.5" />
            Check-out {{ detail.fiche.heure_check_out }}
          </span>
          <span
            v-if="detail.fiche.heure_check_in"
            class="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-slate-700"
          >
            <Clock class="h-3.5 w-3.5" />
            Check-in {{ detail.fiche.heure_check_in }}
          </span>
          <span
            v-if="detail.fiche.adultes !== null || detail.fiche.enfants !== null"
            class="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-slate-700"
          >
            <Users class="h-3.5 w-3.5" />
            {{ detail.fiche.adultes ?? 0 }} ad.
            <span v-if="detail.fiche.enfants">· {{ detail.fiche.enfants }} enf.</span>
          </span>
          <span
            v-if="detail.fiche.nom_client"
            class="rounded-lg bg-indigo-50 px-2.5 py-1 font-semibold text-indigo-800"
          >
            Client : {{ detail.fiche.nom_client }}
          </span>
        </div>

        <div v-if="detail.fiche.etiquettes.length > 0" class="mt-3 flex flex-wrap gap-1.5">
          <span
            v-for="tag in detail.fiche.etiquettes"
            :key="tag.nom"
            class="rounded-md px-2.5 py-0.5 text-xs font-semibold text-white"
            :style="{ backgroundColor: tag.couleur || '#0f766e' }"
          >
            {{ tag.nom }}
          </span>
        </div>

        <div
          v-if="detail.fiche.consignes_reception"
          class="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"
        >
          <span class="font-bold">Consignes :</span> {{ detail.fiche.consignes_reception }}
        </div>
      </section>

      <!-- Zone d'action principale (Comportement a) -->
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <button
          v-if="detail.fiche.action_principale"
          type="button"
          :disabled="transitioning"
          class="w-full rounded-2xl px-5 py-4 text-lg font-bold shadow-sm transition active:scale-[0.99] disabled:opacity-60"
          :class="primaryBtnClass"
          @click="doTransition(detail.fiche.action_principale.cible)"
        >
          {{ transitioning ? 'Mise à jour…' : detail.fiche.action_principale.libelle }}
        </button>

        <p v-else class="rounded-xl bg-slate-100 px-4 py-3 text-center text-sm font-medium text-slate-600">
          Aucune action principale disponible pour votre rôle sur ce statut.
        </p>

        <div class="mt-3 flex flex-wrap gap-2">
          <button
            v-for="st in secondaryTransitions"
            :key="st"
            type="button"
            :disabled="transitioning"
            class="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            @click="doTransition(st)"
          >
            {{ STATUT_LABELS[st] }}
          </button>

          <button
            type="button"
            class="ml-auto inline-flex items-center gap-1.5 rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2 text-xs font-bold text-rose-800 hover:bg-rose-100"
            @click="showIncidentModal = true"
          >
            <AlertTriangle class="h-4 w-4" />
            Signaler un incident
          </button>
        </div>
      </section>

      <!-- Note ménage du jour -->
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 class="mb-2 text-sm font-bold text-slate-800">Note ménage du jour</h2>
        <div class="flex gap-2">
          <input
            v-model="noteText"
            type="text"
            placeholder="Ajouter une remarque terrain…"
            class="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="button"
            :disabled="noteSaving"
            class="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white disabled:opacity-60"
            @click="saveNote"
          >
            Enregistrer
          </button>
        </div>
      </section>

      <!-- Incidents ouverts -->
      <section v-if="detail.incidents_ouverts.length > 0" class="rounded-2xl border border-rose-200 bg-white p-4 shadow-xs">
        <h2 class="mb-3 flex items-center gap-2 text-sm font-bold text-rose-800">
          <AlertTriangle class="h-4 w-4" />
          Incidents ouverts ({{ detail.incidents_ouverts.length }})
        </h2>

        <div class="space-y-3">
          <div
            v-for="inc in detail.incidents_ouverts"
            :key="inc.id"
            class="rounded-xl border border-slate-200 bg-slate-50 p-3"
          >
            <div class="flex items-start justify-between gap-2">
              <div>
                <div class="flex flex-wrap items-center gap-1.5">
                  <span class="font-bold text-slate-900">{{ inc.titre }}</span>
                  <span class="rounded-full border px-2 py-0.5 text-[11px] font-semibold" :class="GRAVITE_BADGES[inc.gravite]">
                    {{ GRAVITE_LABELS[inc.gravite] }}
                  </span>
                  <span v-if="inc.bloquer_chambre" class="rounded-full bg-rose-600 px-2 py-0.5 text-[11px] font-bold text-white">
                    Chambre bloquée
                  </span>
                </div>
                <p class="mt-1 text-xs text-slate-500">
                  {{ CATEGORIE_INCIDENT_LABELS[inc.categorie] }}
                  <span v-if="inc.signale_par_nom">· par {{ inc.signale_par_nom }}</span>
                  · {{ formatDateHeure(inc.cree_le) }}
                </p>
                <p v-if="inc.description" class="mt-1.5 text-sm text-slate-700">{{ inc.description }}</p>
              </div>

              <button
                v-if="auth.isManager || auth.role === 'maintenance'"
                type="button"
                class="shrink-0 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                @click="resolveIncident(inc.id)"
              >
                Résoudre
              </button>
            </div>

            <div v-if="inc.photos.length > 0" class="mt-2.5 flex flex-wrap gap-2">
              <a
                v-for="photo in inc.photos"
                :key="photo.id"
                :href="photo.url"
                target="_blank"
                rel="noopener"
              >
                <img
                  :src="photo.url"
                  alt="Photo incident"
                  class="h-20 w-20 rounded-lg border border-slate-200 object-cover"
                />
              </a>
            </div>
          </div>
        </div>
      </section>

      <!-- Fiche technique permanente repliable -->
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <button
          type="button"
          class="flex w-full items-center justify-between text-left"
          @click="showTechDetails = !showTechDetails"
        >
          <span class="flex items-center gap-2 text-sm font-bold text-slate-800">
            <BedDouble class="h-4 w-4 text-teal-700" />
            Détails permanents de la chambre
          </span>
          <ChevronUp v-if="showTechDetails" class="h-4 w-4 text-slate-500" />
          <ChevronDown v-else class="h-4 w-4 text-slate-500" />
        </button>

        <div v-if="showTechDetails" class="mt-3 space-y-2 border-t border-slate-100 pt-3 text-sm text-slate-700">
          <div class="grid grid-cols-2 gap-2 text-xs">
            <div><span class="text-slate-500">Type :</span> {{ detail.chambre.type_chambre || '—' }}</div>
            <div><span class="text-slate-500">Lits :</span> {{ detail.chambre.configuration_lits || '—' }}</div>
            <div><span class="text-slate-500">Capacité :</span> {{ detail.chambre.capacite_personnes ?? '—' }} pers.</div>
            <div>
              <span class="text-slate-500">Durée estimée :</span>
              {{ detail.chambre.duree_estimee_recouche_min ?? '—' }} / {{ detail.chambre.duree_estimee_depart_min ?? '—' }} min
            </div>
          </div>

          <div v-if="detail.chambre.equipements.length > 0" class="flex flex-wrap gap-1.5 pt-1">
            <span
              v-for="eq in detail.chambre.equipements"
              :key="eq"
              class="rounded-lg bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700"
            >
              {{ eq }}
            </span>
          </div>

          <p v-if="detail.chambre.notes_permanentes" class="rounded-xl bg-slate-50 p-2.5 text-xs text-slate-700">
            {{ detail.chambre.notes_permanentes }}
          </p>

          <div v-if="auth.isManager && detail.tags_nfc.length > 0" class="pt-1 text-xs text-slate-500">
            Pastilles NFC actives : {{ detail.tags_nfc.length }}
          </div>
        </div>
      </section>

      <!-- Historique récent -->
      <section v-if="detail.historique.length > 0" class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 class="mb-3 flex items-center gap-2 text-sm font-bold text-slate-800">
          <History class="h-4 w-4 text-slate-500" />
          Historique récent
        </h2>

        <ul class="space-y-2 text-xs">
          <li
            v-for="h in detail.historique"
            :key="h.id"
            class="flex items-start justify-between gap-2 border-b border-slate-100 pb-2 last:border-0 last:pb-0"
          >
            <div>
              <span class="font-semibold text-slate-800">{{ TYPE_ACTION_LABELS[h.type_action] }}</span>
              <span v-if="h.via_nfc" class="ml-1 rounded bg-teal-50 px-1.5 py-0.5 text-[10px] font-bold text-teal-700">
                NFC
              </span>
              <span v-if="h.nouveau_statut" class="ml-1 text-slate-600">
                → {{ STATUT_LABELS[h.nouveau_statut as StatutMenage] || h.nouveau_statut }}
              </span>
              <div class="text-slate-500">
                {{ h.user_nom || 'Système' }}
                <span v-if="h.commentaire">· {{ h.commentaire }}</span>
              </div>
            </div>
            <span class="shrink-0 text-slate-400">{{ formatDateHeure(h.cree_le) }}</span>
          </li>
        </ul>
      </section>
    </div>

    <!-- Modal création incident -->
    <div
      v-if="showIncidentModal"
      class="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 sm:items-center sm:p-4"
      @click.self="showIncidentModal = false"
    >
      <div class="max-h-[90vh] w-full max-w-md overflow-y-auto rounded-t-2xl bg-white p-5 sm:rounded-2xl">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-lg font-bold text-slate-900">Signaler un incident</h3>
          <button type="button" class="text-sm font-semibold text-slate-500" @click="showIncidentModal = false">
            Fermer
          </button>
        </div>

        <form class="space-y-3" @submit.prevent="submitIncident">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Catégorie</label>
              <select v-model="incidentForm.categorie" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                <option v-for="(label, key) in CATEGORIE_INCIDENT_LABELS" :key="key" :value="key">
                  {{ label }}
                </option>
              </select>
            </div>
            <div>
              <label class="mb-1 block text-xs font-semibold text-slate-700">Gravité</label>
              <select v-model="incidentForm.gravite" class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                <option v-for="(label, key) in GRAVITE_LABELS" :key="key" :value="key">
                  {{ label }}
                </option>
              </select>
            </div>
          </div>

          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Résumé</label>
            <input
              v-model="incidentForm.titre"
              type="text"
              required
              placeholder="ex. Fuite lavabo, ampoule grillée"
              class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-700">Détails</label>
            <textarea
              v-model="incidentForm.description"
              rows="2"
              class="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <label class="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs font-semibold text-rose-900">
            <input v-model="incidentForm.bloquer_chambre" type="checkbox" class="h-4 w-4 accent-rose-600" />
            Bloquer la chambre (passe hors service)
          </label>

          <div>
            <label class="mb-1 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
              <Camera class="h-4 w-4" />
              Photos (optionnel)
            </label>
            <input
              type="file"
              accept="image/*"
              capture="environment"
              multiple
              class="block w-full text-xs text-slate-600"
              @change="onSelectPhotos"
            />
          </div>

          <button
            type="submit"
            :disabled="incidentSaving"
            class="w-full rounded-xl bg-rose-600 px-4 py-3 text-sm font-bold text-white hover:bg-rose-700 disabled:opacity-60"
          >
            {{ incidentSaving ? 'Envoi…' : 'Envoyer le signalement' }}
          </button>
        </form>
      </div>
    </div>
  </AppShell>
</template>
