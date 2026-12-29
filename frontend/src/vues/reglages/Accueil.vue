<script setup lang="ts">
import { BedDouble, Building2, ChevronRight, CircleUser, KeyRound, LogOut, Nfc, SlidersHorizontal, UsersRound } from 'lucide-vue-next'
import { computed } from 'vue'
import type { Permission } from '../../api/types'
import { demander } from '../../composants/confirmation'
import { ROLES } from '../../domaine/libelles'
import { useAvis } from '../../stores/avis'
import { useFile } from '../../stores/file'
import { useSession } from '../../stores/session'

const session = useSession()
const file = useFile()
const avis = useAvis()

const entrees = computed(() => {
  const liste: { vers: string; nom: string; aide: string; icone: unknown; permission?: Permission; superAdmin?: boolean }[] = [
    { vers: 'chambres', nom: 'Chambres et étages', aide: 'Créer, décrire, archiver', icone: BedDouble, permission: 'structure.gerer' },
    { vers: 'pastilles', nom: 'Pastilles NFC', aide: 'Encoder et poser les pastilles', icone: Nfc, permission: 'pastilles.gerer' },
    { vers: 'equipe', nom: 'Équipe', aide: 'Comptes, rôles, mots de passe', icone: UsersRound, permission: 'equipe.gerer' },
    { vers: 'hotel', nom: 'Hôtel', aide: 'Contrôle des chambres, confidentialité', icone: SlidersHorizontal, permission: 'hotel.configurer' },
    { vers: 'cles-api', nom: 'Clés API', aide: 'Relier le logiciel de réception', icone: KeyRound, permission: 'cles_api.gerer' },
    { vers: 'hotels', nom: 'Tous les hôtels', aide: 'Créer un hôtel, en désactiver un', icone: Building2, superAdmin: true },
    { vers: 'compte', nom: 'Mon compte', aide: 'Mot de passe, appareils connectés', icone: CircleUser },
  ]
  return liste.filter(
    (e) => (!e.permission || session.peut(e.permission)) && (!e.superAdmin || session.compte?.super_admin),
  )
})

async function deconnecter() {
  const attente = file.enAttente.length
  if (attente) {
    const suite = await demander({
      titre: `${attente} action${attente > 1 ? 's' : ''} pas encore envoyée${attente > 1 ? 's' : ''}`,
      texte: 'Elles restent sur ce téléphone et partiront à votre prochaine connexion ici.',
      oui: 'Se déconnecter quand même',
      danger: true,
    })
    if (suite === null) return
  }
  try {
    await session.deconnecter()
  } catch (erreur) {
    avis.erreur(erreur)
  }
}
</script>

<template>
  <h1 class="mb-1 text-2xl font-semibold">Réglages</h1>
  <p class="mb-4 text-discret">
    {{ session.compte!.nom }}{{ session.acces ? ` · ${ROLES[session.acces.role]}` : '' }}
  </p>
  <ul class="carte divide-y divide-trait">
    <li v-for="e in entrees" :key="e.vers">
      <RouterLink :to="`/reglages/${e.vers}`" class="flex min-h-16 items-center gap-4 px-4 py-2 hover:bg-marine-clair">
        <component :is="e.icone" :size="22" class="shrink-0 text-discret" aria-hidden="true" />
        <span class="flex-1"><span class="block font-semibold">{{ e.nom }}</span><span class="block text-sm text-discret">{{ e.aide }}</span></span>
        <ChevronRight :size="20" class="text-discret" aria-hidden="true" />
      </RouterLink>
    </li>
  </ul>
  <button type="button" class="btn mt-4" @click="deconnecter"><LogOut :size="19" />Se déconnecter</button>
</template>
