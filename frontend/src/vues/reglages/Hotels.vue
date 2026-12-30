<script setup lang="ts">
import { Plus } from 'lucide-vue-next'
import { onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, messageDe, obtenir } from '../../api/client'
import type { Hotel } from '../../api/types'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import Feuille from '../../composants/Feuille.vue'
import { demander } from '../../composants/confirmation'
import { useEnvoi } from '../../composants/envoi'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

const session = useSession()
const routeur = useRouter()
const avis = useAvis()
const { enCours, message, champs, envoyer } = useEnvoi()
const hotels = ref<Hotel[]>([])
const creation = ref(false)
const f = reactive({ nom: '', slug: '' })
watch(
  () => f.nom,
  (nom) => {
    f.slug = nom
      .normalize('NFD')
      .replace(/\p{M}/gu, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 60)
  },
)

async function relire() {
  try {
    hotels.value = await obtenir(api.GET('/hotels'))
  } catch (e) {
    avis.montrer(messageDe(e), 'erreur')
  }
}
onMounted(relire)

async function creer() {
  const ok = await envoyer(async () => {
    const hotel = await obtenir(api.POST('/hotels', { body: { nom: f.nom.trim(), slug: f.slug } }))
    await session.actualiser()
    session.choisirHotel(hotel.id)
  })
  if (ok) await routeur.push('/reglages/chambres')
}
async function basculer(hotel: Hotel) {
  if (hotel.actif) {
    const suite = await demander({
      titre: `Désactiver ${hotel.nom} ?`,
      texte: "Plus personne n'y aura accès. Les données sont conservées et l'hôtel peut être réactivé.",
      oui: 'Désactiver',
      danger: true,
    })
    if (suite === null) return
  }
  try {
    await obtenir(api.PATCH('/hotels/{hotel_id}', { params: { path: { hotel_id: hotel.id } }, body: { actif: !hotel.actif } }))
    await session.actualiser()
  } catch (e) {
    avis.erreur(e)
  }
  await relire()
}
</script>

<template>
  <EnTeteReglage titre="Tous les hôtels">
    <button type="button" class="btn btn-principal" @click="creation = true"><Plus :size="19" />Hôtel</button>
  </EnTeteReglage>
  <ul class="carte divide-y divide-trait">
    <li v-for="h in hotels" :key="h.id" class="flex min-h-16 items-center gap-3 px-4 py-2">
      <span class="flex-1" :class="!h.actif && 'text-discret'">
        <span class="block font-semibold">{{ h.nom }}</span>
        <span class="block text-sm text-discret">{{ h.slug }}{{ h.actif ? '' : ' · désactivé' }}</span>
      </span>
      <button type="button" class="btn" :class="h.actif && 'btn-danger'" @click="basculer(h)">{{ h.actif ? 'Désactiver' : 'Réactiver' }}</button>
    </li>
  </ul>
  <Feuille v-if="creation" titre="Nouvel hôtel" @fermer="creation = false">
    <form class="space-y-4" @submit.prevent="creer">
      <Champ nom="Nom" :erreur="champs.nom"><input v-model="f.nom" class="saisie" required maxlength="120" /></Champ>
      <Champ nom="Nom court" aide="Lettres sans accent, chiffres et tirets" :erreur="champs.slug"><input v-model="f.slug" class="saisie" required minlength="2" maxlength="60" pattern="[a-z0-9]+(-[a-z0-9]+)*" /></Champ>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal w-full" :disabled="enCours">Créer l'hôtel</button>
    </form>
  </Feuille>
</template>
