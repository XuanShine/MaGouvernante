<script setup lang="ts">
import { Check, Copy, Nfc, Plus, Printer, QrCode, Trash2 } from 'lucide-vue-next'
import QRCode from 'qrcode'
import { computed, onUnmounted, ref } from 'vue'
import { api, obtenir } from '../../api/client'
import type { Chambre, Pastille } from '../../api/types'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import Feuille from '../../composants/Feuille.vue'
import { demander } from '../../composants/confirmation'
import { useLecture } from '../../composants/lecture'
import { moment } from '../../domaine/dates'
import { ecrirePastille, nfcDisponible } from '../../domaine/nfc'
import { useAvis } from '../../stores/avis'
import { useProgramme } from '../../stores/programme'
import { useSession } from '../../stores/session'

const session = useSession()
const programme = useProgramme()
const avis = useAvis()
const { donnees, erreur, relire } = useLecture(async (hotel_id) => {
  const params = { path: { hotel_id } }
  const [chambres, pastilles] = await Promise.all([
    obtenir(api.GET('/hotels/{hotel_id}/chambres', { params })),
    obtenir(api.GET('/hotels/{hotel_id}/pastilles', { params })),
  ])
  return { chambres, pastilles }
})
const sansPastille = computed(
  () => donnees.value?.chambres.filter((c) => !donnees.value!.pastilles.some((p) => p.chambre_id === c.id)).length ?? 0,
)
const pastillesDe = (c: Chambre) => donnees.value?.pastilles.filter((p) => p.chambre_id === c.id) ?? []
const nomDe = (p: Pastille) => donnees.value?.chambres.find((c) => c.id === p.chambre_id)?.nom ?? ''

async function modifier(action: () => Promise<unknown>) {
  try {
    await action()
    await relire()
    // Les autres écrans reconnaissent aussitôt la pastille, même hors ligne.
    void programme.chargerReferences().catch(() => {})
  } catch (e) {
    avis.erreur(e)
  }
}
const creer = (chambre_id: number) =>
  obtenir(api.POST('/hotels/{hotel_id}/pastilles', { params: { path: { hotel_id: session.hotel!.id } }, body: { chambre_id } }))

const creerManquantes = () =>
  modifier(async () => {
    for (const c of donnees.value!.chambres) if (!pastillesDe(c).length) await creer(c.id)
  })

async function revoquer(p: Pastille) {
  const suite = await demander({
    titre: `Supprimer la pastille de la chambre ${nomDe(p)} ?`,
    texte: "La puce ou le QR code posé dans la chambre n'ouvrira plus rien.",
    oui: 'Supprimer',
    danger: true,
  })
  if (suite === null) return
  await modifier(() =>
    obtenir(
      api.DELETE('/hotels/{hotel_id}/pastilles/{pastille_id}', {
        params: { path: { hotel_id: session.hotel!.id, pastille_id: p.id } },
      }),
    ),
  )
}

async function copier(p: Pastille) {
  try {
    await navigator.clipboard.writeText(p.url)
    avis.montrer('Adresse copiée')
  } catch {
    avis.montrer(`Copie refusée par le navigateur. Adresse : ${p.url}`, 'erreur')
  }
}

// ── QR code ──
const qr = ref<{ pastille: Pastille; image: string } | null>(null)
async function montrerQr(pastille: Pastille) {
  qr.value = { pastille, image: await QRCode.toDataURL(pastille.url, { width: 720, margin: 2 }) }
}
const imprimer = () => window.print()

// ── Encodage ──
const encodage = ref<{ pastille: Pastille; arret: AbortController; fait: boolean } | null>(null)
async function encoder(pastille: Pastille) {
  const arret = new AbortController()
  encodage.value = { pastille, arret, fait: false }
  try {
    await ecrirePastille(pastille.url, arret.signal)
    navigator.vibrate?.([50, 40, 80])
    if (encodage.value) encodage.value.fait = true
  } catch {
    if (!arret.signal.aborted) avis.montrer("La pastille n'a pas été écrite. Rapprochez le téléphone et réessayez.", 'erreur')
    encodage.value = null
  }
}
function finEncodage() {
  encodage.value?.arret.abort()
  encodage.value = null
}
onUnmounted(finEncodage)
</script>

<template>
  <EnTeteReglage titre="Pastilles NFC">
    <button v-if="sansPastille" type="button" class="btn btn-principal" @click="creerManquantes"><Plus :size="19" />Créer les {{ sansPastille }} manquantes</button>
  </EnTeteReglage>
  <p class="mb-4 text-discret">
    Chaque pastille contient l'adresse de sa chambre. Approcher un téléphone l'ouvre directement, sur iPhone comme sur Android.
    {{ nfcDisponible ? '' : "L'écriture d'une puce demande Chrome sur Android ; sinon, copiez l'adresse dans une application d'encodage, ou imprimez le QR code." }}
  </p>
  <p v-if="erreur" role="alert" class="mb-3 text-alerte">{{ erreur }}</p>

  <ul class="carte divide-y divide-trait">
    <li v-for="c in donnees?.chambres" :key="c.id" class="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2">
      <span class="w-16 font-porte text-2xl font-semibold">{{ c.nom }}</span>
      <div class="min-w-52 flex-1">
        <div v-for="p in pastillesDe(c)" :key="p.id" class="flex flex-wrap items-center gap-1">
          <span class="flex-1 basis-40 text-sm text-discret">{{ p.dernier_scan_le ? `Scannée : ${moment(p.dernier_scan_le, session.fuseau)}` : 'Jamais scannée' }}</span>
          <button v-if="nfcDisponible" type="button" class="btn" @click="encoder(p)"><Nfc :size="18" />Encoder</button>
          <button type="button" class="btn-icone" :aria-label="`Copier l'adresse, chambre ${c.nom}`" @click="copier(p)"><Copy :size="19" /></button>
          <button type="button" class="btn-icone" :aria-label="`QR code, chambre ${c.nom}`" @click="montrerQr(p)"><QrCode :size="19" /></button>
          <button type="button" class="btn-icone text-alerte" :aria-label="`Supprimer la pastille, chambre ${c.nom}`" @click="revoquer(p)"><Trash2 :size="19" /></button>
        </div>
        <button v-if="!pastillesDe(c).length" type="button" class="btn" @click="modifier(() => creer(c.id))"><Plus :size="18" />Créer</button>
      </div>
    </li>
  </ul>

  <Feuille v-if="qr" :titre="`Chambre ${nomDe(qr.pastille)}`" @fermer="qr = null">
    <div class="text-center">
      <p class="font-porte text-5xl font-semibold">{{ nomDe(qr.pastille) }}</p>
      <img :src="qr.image" alt="QR code de la chambre" class="mx-auto w-64" />
      <p class="text-sm break-all text-discret">{{ qr.pastille.url }}</p>
      <button type="button" class="btn sans-impression mt-4" @click="imprimer"><Printer :size="19" />Imprimer</button>
    </div>
  </Feuille>
  <Feuille v-if="encodage" :titre="`Pastille de la chambre ${nomDe(encodage.pastille)}`" @fermer="finEncodage">
    <p class="flex flex-col items-center gap-4 py-8 text-center text-lg" role="status">
      <component :is="encodage.fait ? Check : Nfc" :size="56" :class="encodage.fait ? 'text-prete' : 'text-laiton'" />
      {{ encodage.fait ? 'Pastille écrite. Vous pouvez la poser.' : 'Approchez le téléphone de la pastille.' }}
    </p>
  </Feuille>
</template>
