<script setup lang="ts">
import { BedDouble, Building2, ChevronRight, CircleUser, IdCard, KeyRound, LogOut, SlidersHorizontal, UsersRound } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import type { Permission, TypePointage } from '../../api/types'
import { demander } from '../../composants/confirmation'
import { moment } from '../../domaine/dates'
import { ROLES } from '../../domaine/libelles'
import { useAvis } from '../../stores/avis'
import { useFile } from '../../stores/file'
import { horloge } from '../../stores/horloge'
import { useSession } from '../../stores/session'

const session = useSession()
const file = useFile()
const avis = useAvis()
const routeur = useRouter()

const entrees = computed(() => {
  const liste: { vers: string; nom: string; aide: string; icone: unknown; permission?: Permission; superAdmin?: boolean }[] = [
    { vers: 'chambres', nom: 'Chambres et étages', aide: 'Créer, décrire, archiver', icone: BedDouble, permission: 'structure.gerer' },
    { vers: 'equipe', nom: 'Équipe', aide: 'Comptes, rôles, mots de passe', icone: UsersRound, permission: 'equipe.gerer' },
    { vers: 'roles', nom: 'Rôles', aide: 'Droits et pointage de chaque rôle', icone: IdCard, permission: 'roles.configurer' },
    { vers: 'hotel', nom: 'Hôtel', aide: 'Nom, fuseau horaire, heure de planification', icone: SlidersHorizontal, permission: 'hotel.configurer' },
    { vers: 'cles-api', nom: 'Clés API', aide: 'Relier le logiciel de réception', icone: KeyRound, permission: 'cles_api.gerer' },
    { vers: 'hotels', nom: 'Tous les hôtels', aide: 'Créer un hôtel, en désactiver un', icone: Building2, superAdmin: true },
    { vers: 'compte', nom: 'Mon compte', aide: 'Mot de passe, appareils connectés', icone: CircleUser },
  ]
  return liste.filter(
    (e) => (!e.permission || session.peut(e.permission)) && (!e.superAdmin || session.compte?.super_admin),
  )
})

/** Ce qui n'est pas encore envoyé reste sur ce téléphone : la personne doit le savoir avant de partir. */
async function partirQuandMeme(retour: string, oui: string): Promise<boolean> {
  const attente = file.enAttente.length
  if (!attente) return true
  const suite = await demander({
    titre: `${attente} action${attente > 1 ? 's' : ''} pas encore envoyée${attente > 1 ? 's' : ''}`,
    texte: `Elles restent sur ce téléphone et partiront à votre prochaine ${retour} ici.`,
    oui,
    danger: true,
  })
  return suite !== null
}

// ── Pointage ──
const pointage = computed(() => session.acces?.dernier_pointage)
const etat = computed(() => {
  if (!session.doitPointer) return `Arrivée pointée à ${moment(pointage.value!.instant, session.fuseau, horloge.value)}`
  // Une arrivée d'hier, sans départ, ne dit rien d'aujourd'hui.
  return pointage.value?.type === 'out' ? `Dernier départ : ${moment(pointage.value.instant, session.fuseau, horloge.value)}` : ''
})
const enCours = ref(false)

async function pointer(type: TypePointage) {
  if (enCours.value) return
  enCours.value = true
  try {
    if (type === 'out') {
      await file.vider()
      if (!(await partirQuandMeme('arrivée', 'Partir quand même'))) return
    }
    await session.pointer(type)
    if (type === 'in') await routeur.push('/')
  } catch (erreur) {
    avis.erreur(erreur)
  } finally {
    enCours.value = false
  }
}

async function deconnecter() {
  if (!(await partirQuandMeme('connexion', 'Se déconnecter quand même'))) return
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
    {{ session.compte!.nom }}{{ session.acces?.role ? ` · ${ROLES[session.acces.role]}` : '' }}
  </p>
  <p v-if="session.doitPointer" class="mb-4 text-lg font-semibold" role="status">Pointez votre arrivée pour ouvrir l'application.</p>
  <ul v-else class="carte divide-y divide-trait">
    <li v-for="e in entrees" :key="e.vers">
      <RouterLink :to="`/reglages/${e.vers}`" class="flex min-h-16 items-center gap-4 px-4 py-2 hover:bg-marine-clair">
        <component :is="e.icone" :size="22" class="shrink-0 text-discret" aria-hidden="true" />
        <span class="flex-1"><span class="block font-semibold">{{ e.nom }}</span><span class="block text-sm text-discret">{{ e.aide }}</span></span>
        <ChevronRight :size="20" class="text-discret" aria-hidden="true" />
      </RouterLink>
    </li>
  </ul>
  <div class="mt-4 flex flex-wrap gap-2 sm:max-w-md">
    <template v-if="session.acces?.pointage_requis">
      <button type="button" class="btn btn-vert flex-1" :disabled="enCours || !session.doitPointer" @click="pointer('in')">Arrivé</button>
      <button type="button" class="btn btn-rouge flex-1" :disabled="enCours || session.doitPointer" @click="pointer('out')">Parti</button>
    </template>
    <button type="button" class="btn" @click="deconnecter"><LogOut :size="19" />Se déconnecter</button>
  </div>
  <p v-if="session.acces?.pointage_requis && etat" class="mt-2 text-discret">{{ etat }}</p>
</template>
