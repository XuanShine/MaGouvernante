<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api, obtenir } from '../../api/client'
import type { RoleMembre } from '../../api/types'
import Bascule from '../../composants/Bascule.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import { useEnvoi } from '../../composants/envoi'
import { REGLAGES_ROLES, ROLES, ROLES_MEMBRE } from '../../domaine/libelles'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

type Champ = (typeof REGLAGES_ROLES)[number]['champ']
type Choix = Record<Champ, RoleMembre[]>

const session = useSession()
const { enCours, message, envoyer } = useEnvoi()

const enregistres = computed(
  () => Object.fromEntries(REGLAGES_ROLES.map(({ champ }) => [champ, session.hotel?.[champ] ?? []])) as Choix,
)
const choix = ref<Choix>({ ...enregistres.value })
// Un autre réglage de l'hôtel peut changer pendant la saisie : seuls les rôles comptent ici.
watch(
  () => JSON.stringify(enregistres.value),
  () => (choix.value = { ...enregistres.value }),
)

function choisir(champ: Champ, role: RoleMembre, oui: boolean) {
  const autres = choix.value[champ].filter((r) => r !== role)
  choix.value = { ...choix.value, [champ]: oui ? [...autres, role] : autres }
}

async function enregistrer() {
  const params = { path: { hotel_id: session.hotel!.id } }
  const ok = await envoyer(async () => {
    await obtenir(api.PATCH('/hotels/{hotel_id}', { params, body: choix.value }))
    await session.actualiser()
  })
  if (ok) useAvis().montrer('Rôles enregistrés')
}
</script>

<template>
  <EnTeteReglage titre="Rôles" />
  <form class="max-w-2xl space-y-4" @submit.prevent="enregistrer">
    <p class="text-discret">Ces choix valent aussi pour les clés API, sauf le pointage.</p>
    <section v-for="r in ROLES_MEMBRE" :key="r" class="carte px-4 py-3" :aria-labelledby="`role-${r}`">
      <h2 :id="`role-${r}`" class="mb-1 text-lg font-semibold">{{ ROLES[r] }}</h2>
      <Bascule
        v-for="{ champ, nom, aide } in REGLAGES_ROLES"
        :key="champ"
        :model-value="choix[champ].includes(r)"
        :nom
        :aide
        @update:model-value="(oui) => choisir(champ, r, oui)"
      />
    </section>
    <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
    <button class="btn btn-principal w-full sm:w-auto" :disabled="enCours">Enregistrer</button>
  </form>
</template>
