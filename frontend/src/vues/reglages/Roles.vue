<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api, obtenir } from '../../api/client'
import type { RoleMembre } from '../../api/types'
import Bascule from '../../composants/Bascule.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import { useEnvoi } from '../../composants/envoi'
import { ROLES, ROLES_MEMBRE } from '../../domaine/libelles'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

const session = useSession()
const { enCours, message, envoyer } = useEnvoi()
const pointage = ref<RoleMembre[]>([])

const enregistres = computed(() => session.hotel?.roles_pointage ?? [])
watch(enregistres, (roles) => (pointage.value = [...roles]), { immediate: true })

function choisir(role: RoleMembre, oui: boolean) {
  pointage.value = oui ? [...pointage.value, role] : pointage.value.filter((r) => r !== role)
}

async function enregistrer() {
  const params = { path: { hotel_id: session.hotel!.id } }
  const ok = await envoyer(async () => {
    await obtenir(api.PATCH('/hotels/{hotel_id}', { params, body: { roles_pointage: pointage.value } }))
    await session.actualiser()
  })
  if (ok) useAvis().montrer('Rôles enregistrés')
}
</script>

<template>
  <EnTeteReglage titre="Rôles" />
  <form class="max-w-2xl space-y-4" @submit.prevent="enregistrer">
    <p class="text-discret">
      Avec le pointage, les personnes de ce rôle n'ont accès à l'application qu'entre leur arrivée et leur départ. Elles
      pointent dans Réglages, et recommencent chaque jour.
    </p>
    <ul class="carte divide-y divide-trait">
      <li v-for="r in ROLES_MEMBRE" :key="r" class="px-4 py-3">
        <h2 class="font-semibold">{{ ROLES[r] }}</h2>
        <Bascule :model-value="pointage.includes(r)" nom="Pointage" @update:model-value="(oui) => choisir(r, oui)" />
      </li>
    </ul>
    <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
    <button class="btn btn-principal" :disabled="enCours">Enregistrer</button>
  </form>
</template>
