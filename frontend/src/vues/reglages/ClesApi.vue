<script setup lang="ts">
import { Copy, Plus, Trash2 } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { api, obtenir } from '../../api/client'
import type { CleApi, RoleMembre } from '../../api/types'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import Feuille from '../../composants/Feuille.vue'
import { demander } from '../../composants/confirmation'
import { useEnvoi } from '../../composants/envoi'
import { useLecture } from '../../composants/lecture'
import { moment } from '../../domaine/dates'
import { REGLAGES_ROLES, ROLES } from '../../domaine/libelles'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

const session = useSession()
const avis = useAvis()
const { enCours, message, envoyer } = useEnvoi()
const { donnees, erreur, relire } = useLecture((hotel_id) =>
  obtenir(api.GET('/hotels/{hotel_id}/cles-api', { params: { path: { hotel_id } } })),
)
/** Ce que chaque rôle permet toujours. S'y ajoute ce que la direction règle dans Réglages > Rôles. */
const TOUJOURS: [RoleMembre, string][] = [
  ['admin', "Tous les réglages, l'équipe et les clés API"],
  ['receptionniste', "Dire qu'un client est parti"],
  ['gouvernante', "Ménages et vérifications, l'équipe et l'hôtel"],
  ['femme_de_menage', 'Commencer et terminer un ménage'],
  ['maintenance', 'Régler les signalements'],
]
const choixRoles = computed(() =>
  TOUJOURS.map(([role, toujours]) => {
    const regles = REGLAGES_ROLES.filter(({ champ }) => champ !== 'roles_pointage' && session.hotel?.[champ]?.includes(role))
    return { role, aide: [toujours, ...regles.map(({ nom }) => nom.toLowerCase())].join(', ') }
  }),
)
const creation = ref(false)
const nom = ref('')
const roles = ref<RoleMembre[]>([])
const secret = ref('')

function ouvrir() {
  nom.value = secret.value = message.value = ''
  roles.value = ['receptionniste']
  creation.value = true
}
async function creer() {
  const params = { path: { hotel_id: session.hotel!.id } }
  await envoyer(async () => {
    const creee = await obtenir(api.POST('/hotels/{hotel_id}/cles-api', { params, body: { nom: nom.value.trim(), roles: roles.value } }))
    secret.value = creee.secret
  })
  void relire()
}
async function copier() {
  try {
    await navigator.clipboard.writeText(secret.value)
    avis.montrer('Clé copiée')
  } catch {
    message.value = 'Copie refusée par le navigateur : sélectionnez la clé à la main.'
  }
}
async function revoquer(cle: CleApi) {
  const suite = await demander({
    titre: `Supprimer la clé « ${cle.nom} » ?`,
    texte: "Le logiciel qui l'utilise perdra l'accès immédiatement.",
    oui: 'Supprimer',
    danger: true,
  })
  if (suite === null) return
  try {
    await obtenir(
      api.DELETE('/hotels/{hotel_id}/cles-api/{cle_id}', {
        params: { path: { hotel_id: session.hotel!.id, cle_id: cle.id } },
      }),
    )
  } catch (e) {
    avis.erreur(e)
  }
  void relire()
}
</script>

<template>
  <EnTeteReglage titre="Clés API">
    <button type="button" class="btn btn-principal" @click="ouvrir"><Plus :size="19" />Nouvelle clé</button>
  </EnTeteReglage>
  <p class="mb-4 text-discret">
    Une clé donne à un logiciel l'accès à cet hôtel, selon les rôles choisis.
    <a href="/api/docs" target="_blank" rel="noopener" class="font-medium text-marine underline">Documentation de l'API</a>
  </p>
  <p v-if="erreur" role="alert" class="mb-3 text-alerte">{{ erreur }}</p>
  <p v-if="donnees && !donnees.length" class="carte p-8 text-center">Aucune clé pour l'instant.</p>
  <ul v-else class="carte divide-y divide-trait">
    <li v-for="c in donnees" :key="c.id" class="flex items-center gap-3 px-4 py-2">
      <span class="flex-1">
        <span class="block font-semibold">{{ c.nom }}</span>
        <span class="block text-sm">{{ c.roles.map((r) => ROLES[r]).join(', ') }}</span>
        <span class="block text-sm text-discret"><code>{{ c.prefixe }}…</code> · {{ c.derniere_utilisation_le ? `utilisée : ${moment(c.derniere_utilisation_le, session.fuseau)}` : 'jamais utilisée' }}</span>
      </span>
      <button type="button" class="btn-icone text-alerte" :aria-label="`Supprimer la clé ${c.nom}`" @click="revoquer(c)"><Trash2 :size="19" /></button>
    </li>
  </ul>

  <Feuille v-if="creation" titre="Nouvelle clé API" @fermer="creation = false">
    <div v-if="secret" class="space-y-4">
      <p>Copiez cette clé maintenant : elle ne sera plus jamais affichée.</p>
      <code class="block rounded-lg bg-marine-clair p-3 break-all select-all">{{ secret }}</code>
      <p v-if="message" role="alert" class="text-alerte">{{ message }}</p>
      <button type="button" class="btn btn-principal w-full" @click="copier"><Copy :size="18" />Copier la clé</button>
    </div>
    <form v-else class="space-y-4" @submit.prevent="creer">
      <Champ nom="À quoi sert cette clé ?"><input v-model="nom" class="saisie" required maxlength="120" pattern=".*\S.*" placeholder="Logiciel de réception" /></Champ>
      <fieldset>
        <legend class="mb-1 text-sm font-medium">Que peut faire ce logiciel ?</legend>
        <div class="divide-y divide-trait rounded-lg border border-trait">
          <label v-for="{ role, aide } in choixRoles" :key="role" class="flex min-h-11 items-center gap-3 px-3 py-2 first:rounded-t-lg last:rounded-b-lg hover:bg-marine-clair">
            <input v-model="roles" type="checkbox" :value="role" class="size-5 shrink-0 accent-marine" />
            <span>
              <span class="block font-medium">{{ ROLES[role] }}</span>
              <span class="block text-sm text-discret">{{ aide }}</span>
            </span>
          </label>
        </div>
        <p class="mt-1 text-sm text-discret">Plusieurs choix possibles : les droits s'ajoutent.</p>
      </fieldset>
      <p v-if="roles.includes('admin')" class="rounded-lg bg-alerte-clair px-3 py-2 text-sm">Avec « Direction », qui détient la clé contrôle tout l'hôtel. À réserver à un logiciel de confiance.</p>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal w-full" :disabled="enCours || !roles.length">Créer la clé</button>
    </form>
  </Feuille>
</template>
