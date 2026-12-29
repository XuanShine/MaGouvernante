<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, messageDe, obtenir } from '../../api/client'
import type { Session } from '../../api/types'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import { useEnvoi } from '../../composants/envoi'
import { moment } from '../../domaine/dates'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

const session = useSession()
const avis = useAvis()
const profil = useEnvoi()
const secret = useEnvoi()
const f = reactive({ nom: session.compte!.nom, email: session.compte!.email ?? '', actuel: '', nouveau: '' })
const appareils = ref<Session[]>([])
const erreur = ref('')

async function relire() {
  try {
    appareils.value = await obtenir(api.GET('/sessions'))
  } catch (e) {
    erreur.value = messageDe(e)
  }
}
onMounted(relire)

async function enregistrer() {
  const ok = await profil.envoyer(async () =>
    session.retenir(await obtenir(api.PATCH('/moi', { body: { nom: f.nom.trim(), email: f.email.trim() || null } }))),
  )
  if (ok) avis.montrer('Compte enregistré')
}
async function changerMotDePasse() {
  const ok = await secret.envoyer(() =>
    obtenir(api.PUT('/moi/mot-de-passe', { body: { actuel: f.actuel, nouveau: f.nouveau } })),
  )
  if (!ok) return
  f.actuel = f.nouveau = ''
  avis.montrer('Mot de passe changé. Vos autres appareils sont déconnectés.')
  await relire()
}
async function fermer(id: number) {
  try {
    await obtenir(api.DELETE('/sessions/{session_id}', { params: { path: { session_id: id } } }))
  } catch (e) {
    avis.erreur(e)
  }
  await relire()
}
</script>

<template>
  <EnTeteReglage titre="Mon compte" />
  <div class="grid max-w-2xl gap-4">
    <form class="carte space-y-4 p-5" @submit.prevent="enregistrer">
      <p>Identifiant : <strong>{{ session.compte!.identifiant }}</strong></p>
      <Champ nom="Nom affiché" :erreur="profil.champs.value.nom"><input v-model="f.nom" class="saisie" required maxlength="120" autocomplete="name" /></Champ>
      <Champ nom="E-mail (facultatif)" :erreur="profil.champs.value.email"><input v-model="f.email" type="email" class="saisie" maxlength="200" autocomplete="email" /></Champ>
      <p v-if="profil.message.value" role="alert" class="font-medium text-alerte">{{ profil.message.value }}</p>
      <button class="btn btn-principal" :disabled="profil.enCours.value">Enregistrer</button>
    </form>
    <form class="carte space-y-4 p-5" @submit.prevent="changerMotDePasse">
      <h2 class="font-semibold">Changer le mot de passe</h2>
      <input type="text" :value="session.compte!.identifiant" autocomplete="username" hidden readonly />
      <Champ nom="Mot de passe actuel"><input v-model="f.actuel" type="password" class="saisie" required autocomplete="current-password" /></Champ>
      <Champ nom="Nouveau mot de passe" aide="8 caractères au moins" :erreur="secret.champs.value.nouveau"><input v-model="f.nouveau" type="password" class="saisie" required minlength="8" maxlength="200" autocomplete="new-password" /></Champ>
      <p v-if="secret.message.value" role="alert" class="font-medium text-alerte">{{ secret.message.value }}</p>
      <button class="btn btn-principal" :disabled="secret.enCours.value">Changer le mot de passe</button>
    </form>
    <section class="carte p-5">
      <h2 class="mb-2 font-semibold">Appareils connectés</h2>
      <p v-if="erreur" role="alert">{{ erreur }}</p>
      <ul class="divide-y divide-trait">
        <li v-for="a in appareils" :key="a.id" class="flex items-center gap-3 py-2">
          <span class="flex-1">
            <span class="block font-medium">{{ a.appareil || 'Appareil inconnu' }}{{ a.courante ? ' (celui-ci)' : '' }}</span>
            <span class="block text-sm text-discret">Connecté : {{ moment(a.cree_le, session.fuseau) }}</span>
          </span>
          <button v-if="!a.courante" type="button" class="btn btn-danger" @click="fermer(a.id)">Déconnecter</button>
        </li>
      </ul>
    </section>
  </div>
</template>
