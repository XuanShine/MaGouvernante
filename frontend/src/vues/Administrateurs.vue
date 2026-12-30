<script setup lang="ts">
import { ChevronRight, Plus } from 'lucide-vue-next'
import { onMounted, reactive, ref } from 'vue'
import { api, messageDe, obtenir } from '../api/client'
import type { Administrateur, Hotel } from '../api/types'
import Champ from '../composants/Champ.vue'
import Feuille from '../composants/Feuille.vue'
import { useEnvoi } from '../composants/envoi'
import { useAvis } from '../stores/avis'

const avis = useAvis()
const { enCours, message, champs, envoyer } = useEnvoi()
const hotels = ref<Hotel[]>([])
const administrateurs = ref<Administrateur[] | null>(null)
const enEdition = ref<Administrateur | 'nouveau' | null>(null)
const f = reactive({ identifiant: '', nom: '', email: '', mot_de_passe: '', hotel_ids: [] as number[] })

const nomsDe = (a: Administrateur) =>
  hotels.value
    .filter((h) => a.hotel_ids.includes(h.id))
    .map((h) => h.nom)
    .join(', ')

async function relire() {
  try {
    ;[hotels.value, administrateurs.value] = await Promise.all([
      obtenir(api.GET('/hotels')),
      obtenir(api.GET('/administrateurs')),
    ])
  } catch (e) {
    avis.montrer(messageDe(e), 'erreur')
  }
}
onMounted(relire)

function ouvrir(a: Administrateur | null) {
  message.value = ''
  champs.value = {}
  enEdition.value = a ?? 'nouveau'
  Object.assign(f, {
    identifiant: a?.identifiant ?? '',
    nom: a?.nom ?? '',
    email: a?.email ?? '',
    mot_de_passe: '',
    hotel_ids: [...(a?.hotel_ids ?? [])],
  })
}

async function enregistrer() {
  const a = enEdition.value
  const commun = { nom: f.nom.trim(), email: f.email.trim() || null, hotel_ids: f.hotel_ids }
  const ok = await envoyer(async () => {
    if (a === 'nouveau') {
      const body = { ...commun, identifiant: f.identifiant.trim(), mot_de_passe: f.mot_de_passe }
      await obtenir(api.POST('/administrateurs', { body }))
    } else {
      await obtenir(
        api.PATCH('/administrateurs/{utilisateur_id}', {
          params: { path: { utilisateur_id: a!.utilisateur_id } },
          body: { ...commun, ...(f.mot_de_passe && { mot_de_passe: f.mot_de_passe }) },
        }),
      )
    }
  })
  if (!ok) return
  enEdition.value = null
  avis.montrer('Enregistré')
  await relire()
}
</script>

<template>
  <div class="mb-1 flex items-center gap-2">
    <h1 class="flex-1 text-2xl font-semibold">Administrateurs</h1>
    <button type="button" class="btn btn-principal" @click="ouvrir(null)"><Plus :size="19" />Ajouter</button>
  </div>
  <p class="mb-4 text-discret">Chacun crée l'équipe et les chambres de son hôtel, sans voir les autres.</p>
  <p v-if="administrateurs && !administrateurs.length" class="carte p-8 text-center">Aucun administrateur pour l'instant.</p>
  <ul v-else-if="administrateurs" class="carte divide-y divide-trait">
    <li v-for="a in administrateurs" :key="a.utilisateur_id">
      <button type="button" class="flex min-h-16 w-full items-center gap-3 px-4 py-2 text-left hover:bg-marine-clair" @click="ouvrir(a)">
        <span class="flex-1">
          <span class="block font-semibold">{{ a.nom }}</span>
          <span class="block text-sm text-discret">{{ a.identifiant }} · {{ nomsDe(a) || 'aucun hôtel' }}</span>
        </span>
        <ChevronRight :size="20" class="text-discret" aria-hidden="true" />
      </button>
    </li>
  </ul>

  <Feuille v-if="enEdition" :titre="enEdition === 'nouveau' ? 'Nouvel administrateur' : enEdition.nom" @fermer="enEdition = null">
    <form class="space-y-4" autocomplete="off" @submit.prevent="enregistrer">
      <Champ v-if="enEdition === 'nouveau'" nom="Identifiant de connexion" :erreur="champs.identifiant" aide="Pour se connecter. Sans espace.">
        <input v-model="f.identifiant" class="saisie" required minlength="2" maxlength="64" pattern="\s*\S+\s*" autocapitalize="none" autocomplete="off" />
      </Champ>
      <Champ nom="Nom affiché" :erreur="champs.nom"><input v-model="f.nom" class="saisie" required maxlength="120" autocomplete="off" /></Champ>
      <Champ nom="E-mail (facultatif)" :erreur="champs.email"><input v-model="f.email" type="email" class="saisie" maxlength="200" autocomplete="off" /></Champ>
      <Champ :nom="enEdition === 'nouveau' ? 'Mot de passe' : 'Nouveau mot de passe'" :aide="enEdition === 'nouveau' ? '8 caractères au moins' : 'Laisser vide pour ne pas le changer'" :erreur="champs.mot_de_passe">
        <input v-model="f.mot_de_passe" type="password" class="saisie" :required="enEdition === 'nouveau'" minlength="8" maxlength="200" autocomplete="new-password" />
      </Champ>
      <fieldset v-if="hotels.length">
        <legend class="mb-1 text-sm font-medium">Affecté à</legend>
        <div class="divide-y divide-trait rounded-lg border border-trait">
          <label v-for="h in hotels" :key="h.id" class="flex min-h-11 items-center gap-3 px-3 py-2 first:rounded-t-lg last:rounded-b-lg hover:bg-marine-clair">
            <input v-model="f.hotel_ids" type="checkbox" :value="h.id" class="size-5 shrink-0 accent-marine" />
            <span class="font-medium">{{ h.nom }}{{ h.actif ? '' : ' (désactivé)' }}</span>
          </label>
        </div>
      </fieldset>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal w-full" :disabled="enCours">Enregistrer</button>
    </form>
  </Feuille>
</template>
