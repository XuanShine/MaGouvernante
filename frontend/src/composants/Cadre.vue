<script setup lang="ts">
import { Building2, CalendarPlus, ClipboardList, CloudOff, CloudUpload, Settings, TriangleAlert, UserCog, Wrench } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { NavigationFailureType, isNavigationFailure, useRoute, useRouter } from 'vue-router'
import { joignable } from '../api/client'
import { useFile } from '../stores/file'
import { useSession } from '../stores/session'
import FeuilleSynchro from './FeuilleSynchro.vue'

const session = useSession()
const file = useFile()
const route = useRoute()
const routeur = useRouter()
const synchro = ref(false)

const onglets = computed(() => [
  ...(session.compte!.super_admin
    ? [
        { vers: '/hotels', nom: 'Hôtels', icone: Building2, actif: (c: string) => c === '/hotels' },
        { vers: '/administrateurs', nom: 'Administrateurs', icone: UserCog, actif: (c: string) => c === '/administrateurs' },
      ]
    : [
        { vers: '/', nom: 'Programme', icone: ClipboardList, actif: (c: string) => c === '/' || c.startsWith('/chambres') },
        ...(session.peut('fiches.gerer')
          ? [{ vers: '/preparer', nom: 'Préparer', icone: CalendarPlus, actif: (c: string) => c === '/preparer' }]
          : []),
        { vers: '/signalements', nom: 'Signalements', icone: Wrench, actif: (c: string) => c === '/signalements' },
      ]),
  { vers: '/reglages', nom: 'Réglages', icone: Settings, actif: (c: string) => c.startsWith('/reglages') },
])

const etat = computed(() => {
  const attente = file.enAttente.length
  if (file.refusees.length) return { icone: TriangleAlert, texte: `${file.refusees.length} refusée${file.refusees.length > 1 ? 's' : ''}`, classe: 'bg-alerte' }
  if (!joignable.value) return { icone: CloudOff, texte: attente ? `Hors ligne · ${attente}` : 'Hors ligne', classe: 'bg-en-cours' }
  if (attente) return { icone: CloudUpload, texte: `${attente} à envoyer`, classe: 'bg-white/15' }
  return null
})

async function changerHotel(evenement: Event) {
  const champ = evenement.target as HTMLSelectElement
  const id = Number(champ.value)
  // La page affichée appartient à l'hôtel que l'on quitte, et peut retenir la personne si elle n'a pas enregistré.
  if (isNavigationFailure(await routeur.push('/'), NavigationFailureType.aborted)) champ.value = String(session.hotel?.id)
  else session.choisirHotel(id)
}
</script>

<template>
  <div class="flex min-h-dvh flex-col">
    <header class="sticky top-0 z-30 bg-marine text-white pt-[env(safe-area-inset-top)]">
      <div class="mx-auto flex h-14 max-w-6xl items-center gap-3 px-4">
        <select
          v-if="session.compte!.hotels.length > 1"
          class="min-w-0 truncate rounded-lg border border-white/30 bg-marine px-2 py-1.5 font-semibold"
          aria-label="Hôtel"
          :value="session.hotel?.id"
          @change="changerHotel"
        >
          <option v-for="h in session.compte!.hotels" :key="h.hotel.id" :value="h.hotel.id">{{ h.hotel.nom }}</option>
        </select>
        <span v-else class="min-w-0 truncate text-lg font-semibold">{{ session.hotel?.nom ?? 'MaGouvernante' }}</span>
        <nav v-if="!session.doitPointer" class="ml-6 hidden gap-1 md:flex" aria-label="Principal">
          <RouterLink
            v-for="o in onglets"
            :key="o.vers"
            :to="o.vers"
            class="flex min-h-11 items-center gap-2 border-b-3 px-3 font-medium"
            :class="o.actif(route.path) ? 'border-laiton' : 'border-transparent text-white/80 hover:text-white'"
          >
            <component :is="o.icone" :size="19" aria-hidden="true" />{{ o.nom }}
          </RouterLink>
        </nav>
        <button
          v-if="etat"
          type="button"
          class="ml-auto flex min-h-9 shrink-0 items-center gap-1.5 rounded-full px-3 text-sm font-semibold"
          :class="etat.classe"
          @click="synchro = true"
        >
          <component :is="etat.icone" :size="16" aria-hidden="true" />{{ etat.texte }}
        </button>
        <button v-else type="button" class="ml-auto hidden shrink-0 text-sm text-white/80 sm:block" @click="synchro = true">
          {{ session.compte!.nom }}
        </button>
      </div>
    </header>

    <main class="mx-auto w-full max-w-6xl flex-1 px-4 pt-4 pb-28 md:pb-10">
      <slot v-if="session.hotel || route.meta.superAdmin || route.meta.horsHotel" />
      <div v-else class="carte mt-8 p-6 text-center">
        <p class="font-semibold">Votre compte n'est rattaché à aucun hôtel.</p>
        <p class="mt-1 text-discret">Demandez à votre responsable de vous y donner accès.</p>
      </div>
    </main>

    <nav
      v-if="!session.doitPointer"
      class="fixed inset-x-0 bottom-0 z-30 flex border-t border-trait bg-white pb-[env(safe-area-inset-bottom)] md:hidden"
      aria-label="Principal"
    >
      <RouterLink
        v-for="o in onglets"
        :key="o.vers"
        :to="o.vers"
        class="flex min-h-15 flex-1 flex-col items-center justify-center gap-0.5 border-t-3 text-[0.8125rem] font-medium"
        :class="o.actif(route.path) ? 'border-laiton text-marine' : 'border-transparent text-discret'"
      >
        <component :is="o.icone" :size="23" aria-hidden="true" />{{ o.nom }}
      </RouterLink>
    </nav>
    <FeuilleSynchro v-if="synchro" @fermer="synchro = false" />
  </div>
</template>
