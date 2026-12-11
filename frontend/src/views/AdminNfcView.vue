<script setup lang="ts">
import { Copy, Nfc, Plus, QrCode, ShieldOff } from 'lucide-vue-next'
import QRCode from 'qrcode'
import { onMounted, ref } from 'vue'
import AppShell from '../components/AppShell.vue'
import { ApiError, api } from '../services/api'
import { isWebNfcSupported, writeNfcUrl } from '../services/nfc'
import { useMenageStore } from '../stores/menage'
import type { Chambre, TagNfc } from '../types/api'

const menage = useMenageStore()
const webNfc = isWebNfcSupported()

const tags = ref<TagNfc[]>([])
const chambres = ref<Chambre[]>([])
const selectedChambreId = ref<number | ''>('')
const emplacement = ref('Encadrement porte')
const writingTagId = ref<number | null>(null)
const qrPreview = ref<{ chambre: string; url: string; dataUrl: string } | null>(null)

function resolvedNdefUrl(tag: TagNfc): string {
  if (typeof window !== 'undefined' && window.location.origin) {
    return `${window.location.origin}/t/${tag.token}`
  }
  return tag.url_ndef
}

async function loadData() {
  try {
    const [t, c] = await Promise.all([api.listTags(), api.listChambres()])
    tags.value = t
    chambres.value = c
    if (!selectedChambreId.value && c.length > 0) {
      selectedChambreId.value = c[0].id
    }
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur chargement pastilles NFC', 'error')
  }
}

async function createTag() {
  if (!selectedChambreId.value) return
  try {
    await api.createTag(Number(selectedChambreId.value), { emplacement: emplacement.value })
    await loadData()
    menage.showToast('Pastille générée — prête à être encodée', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur création pastille', 'error')
  }
}

async function encodeTagAndroid(tag: TagNfc) {
  writingTagId.value = tag.id
  const url = resolvedNdefUrl(tag)
  try {
    await writeNfcUrl(url)
    menage.showToast(`Pastille encodée pour Ch. ${tag.chambre_nom ?? tag.chambre_id} !`, 'success')
  } catch (err) {
    menage.showToast(err instanceof Error ? err.message : 'Échec écriture NFC', 'error')
  } finally {
    writingTagId.value = null
  }
}

async function copyUrl(tag: TagNfc) {
  const url = resolvedNdefUrl(tag)
  try {
    await navigator.clipboard.writeText(url)
    menage.showToast('URL NDEF copiée (utilisable dans NFC Tools sur iPhone)', 'success')
  } catch {
    menage.showToast(url, 'info')
  }
}

async function openQr(tag: TagNfc) {
  const url = resolvedNdefUrl(tag)
  const dataUrl = await QRCode.toDataURL(url, { width: 280, margin: 2 })
  qrPreview.value = { chambre: tag.chambre_nom ?? String(tag.chambre_id), url, dataUrl }
}

async function revoke(tag: TagNfc) {
  try {
    await api.revokeTag(tag.id)
    await loadData()
    menage.showToast('Pastille révoquée', 'success')
  } catch (err) {
    menage.showToast(err instanceof ApiError ? err.detail : 'Erreur révocation', 'error')
  }
}

onMounted(loadData)
</script>

<template>
  <AppShell>
    <div class="space-y-4">
      <section class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h1 class="mb-1 text-lg font-bold text-slate-900">Pastilles NFC & QR codes</h1>
        <p class="mb-4 text-xs text-slate-500">
          Chaque pastille porte une URL NDEF universelle <code>/t/&lt;token&gt;</code> lisible sur Android et iPhone.
          <span v-if="!webNfc">
            Sur iPhone, copiez l'URL pour l'écrire avec l'application gratuite <strong>NFC Tools</strong>, ou utilisez un téléphone Android sous Chrome pour l'encodage direct en 1 clic.
          </span>
        </p>

        <form class="flex flex-wrap gap-2" @submit.prevent="createTag">
          <select v-model="selectedChambreId" required class="rounded-xl border border-slate-300 px-3 py-2 text-sm">
            <option v-for="c in chambres" :key="c.id" :value="c.id">Chambre {{ c.nom }}</option>
          </select>
          <input
            v-model="emplacement"
            type="text"
            placeholder="Emplacement (ex. Encadrement porte)"
            class="min-w-[180px] flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            :disabled="chambres.length === 0"
            class="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            <Plus class="h-4 w-4" />
            Générer pastille
          </button>
        </form>
      </section>

      <section class="space-y-2.5">
        <div
          v-for="tag in tags"
          :key="tag.id"
          class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
        >
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div class="flex items-center gap-2">
                <span class="text-base font-bold text-slate-900">Chambre {{ tag.chambre_nom ?? tag.chambre_id }}</span>
                <span class="rounded bg-slate-100 px-2 py-0.5 text-xs font-mono text-slate-700">{{ tag.token }}</span>
              </div>
              <p class="mt-0.5 text-xs text-slate-500">{{ tag.emplacement || 'Emplacement non précisé' }}</p>
              <p class="mt-1 break-all text-xs text-teal-800">{{ resolvedNdefUrl(tag) }}</p>
            </div>

            <div class="flex flex-wrap gap-1.5">
              <button
                v-if="webNfc"
                type="button"
                :disabled="writingTagId === tag.id"
                class="inline-flex items-center gap-1 rounded-xl bg-teal-700 px-3 py-1.5 text-xs font-bold text-white"
                @click="encodeTagAndroid(tag)"
              >
                <Nfc class="h-3.5 w-3.5" />
                {{ writingTagId === tag.id ? 'Approchez la pastille…' : 'Encoder NFC' }}
              </button>

              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700"
                @click="copyUrl(tag)"
              >
                <Copy class="h-3.5 w-3.5" />
                Copier URL
              </button>

              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700"
                @click="openQr(tag)"
              >
                <QrCode class="h-3.5 w-3.5" />
                QR
              </button>

              <button
                type="button"
                title="Révoquer cette pastille"
                class="inline-flex items-center gap-1 rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700"
                @click="revoke(tag)"
              >
                <ShieldOff class="h-3.5 w-3.5" />
                Révoquer
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>

    <!-- Modal QR secours -->
    <div
      v-if="qrPreview"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      @click.self="qrPreview = null"
    >
      <div class="w-full max-w-xs rounded-2xl bg-white p-5 text-center shadow-xl">
        <h3 class="text-base font-bold text-slate-900">QR secours — Ch. {{ qrPreview.chambre }}</h3>
        <img :src="qrPreview.dataUrl" alt="QR Code NFC" class="mx-auto my-4 h-56 w-56 rounded-xl border border-slate-200" />
        <p class="break-all text-xs text-slate-500">{{ qrPreview.url }}</p>
        <button
          type="button"
          class="mt-4 w-full rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
          @click="qrPreview = null"
        >
          Fermer
        </button>
      </div>
    </div>
  </AppShell>
</template>
