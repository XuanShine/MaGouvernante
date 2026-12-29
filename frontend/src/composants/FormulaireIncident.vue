<script setup lang="ts">
import { Camera, X } from 'lucide-vue-next'
import { computed, onUnmounted, ref } from 'vue'
import { messageDe } from '../api/client'
import type { CategorieIncident, GraviteIncident } from '../api/types'
import { CATEGORIES_INCIDENT, GRAVITES, LIEUX } from '../domaine/libelles'
import type { Signalement } from '../hors-ligne/base'
import { reduirePhoto } from '../hors-ligne/photo'
import { useAvis } from '../stores/avis'
import { useFile } from '../stores/file'
import { useProgramme } from '../stores/programme'
import Champ from './Champ.vue'
import Feuille from './Feuille.vue'

const props = defineProps<{ chambreId?: number }>()
const emit = defineEmits<{ fermer: [] }>()
const programme = useProgramme()
const file = useFile()
const avis = useAvis()

const dansUneChambre = ref(true)
const chambreId = ref(props.chambreId)
const lieu = ref('')
const etageId = ref<number | null>(null)
const titre = ref('')
const categorie = ref<CategorieIncident>('autre')
const gravite = ref<GraviteIncident>('mineur')
const description = ref('')
const photos = ref<{ blob: Blob; apercu: string }[]>([])
const lecture = ref(false)
const envoi = ref(false)
const message = ref('')
const chambre = computed(() => programme.lignes.find((l) => l.chambre.id === chambreId.value)?.chambre)
const etages = computed(() => programme.programme?.etages ?? [])
const etage = computed(() => etages.value.find((e) => e.id === etageId.value))

async function ajouterPhotos(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  lecture.value = true
  message.value = ''
  for (const fichier of champ.files ?? []) {
    try {
      const blob = await reduirePhoto(fichier)
      photos.value.push({ blob, apercu: URL.createObjectURL(blob) })
    } catch {
      message.value = `« ${fichier.name} » n'est pas une photo lisible.`
    }
  }
  champ.value = ''
  lecture.value = false
}
function retirer(rang: number) {
  URL.revokeObjectURL(photos.value[rang].apercu)
  photos.value.splice(rang, 1)
}
onUnmounted(() => photos.value.forEach((p) => URL.revokeObjectURL(p.apercu)))

async function signaler() {
  if (envoi.value || (dansUneChambre.value && !chambre.value)) return
  envoi.value = true
  const ailleurs = { lieu: lieu.value.trim(), etage_id: etage.value?.id }
  const action: Signalement = {
    nature: 'incident',
    corps: {
      titre: titre.value.trim(),
      categorie: categorie.value,
      gravite: gravite.value,
      description: description.value.trim(),
      ...(dansUneChambre.value ? {} : ailleurs),
    },
    photos: photos.value.map((p) => p.blob),
    photos_envoyees: 0,
  }
  try {
    const emplacement = await (dansUneChambre.value
      ? file.faire(chambre.value!, programme.aujourdhui, action)
      : file.faire([ailleurs.lieu, etage.value?.libelle].filter(Boolean).join(', '), programme.aujourdhui, action))
    avis.montrer(`Incident enregistré : ${emplacement}`)
    emit('fermer')
  } catch (erreur) {
    message.value = messageDe(erreur)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <Feuille :titre="props.chambreId && chambre ? `Incident, chambre ${chambre.nom}` : 'Signaler un incident'" @fermer="emit('fermer')">
    <form class="space-y-4" @submit.prevent="signaler">
      <template v-if="!props.chambreId">
        <fieldset>
          <legend class="mb-1 text-sm font-medium">Où ?</legend>
          <div class="grid grid-cols-2 gap-2">
            <label
              v-for="choix in [true, false]"
              :key="String(choix)"
              class="flex min-h-12 items-center justify-center rounded-lg border border-trait px-3 text-center font-semibold has-checked:border-marine has-checked:bg-marine has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-focus"
            >
              <input v-model="dansUneChambre" type="radio" name="ou" :value="choix" class="sr-only" />
              {{ choix ? 'Dans une chambre' : 'Ailleurs' }}
            </label>
          </div>
        </fieldset>
        <Champ v-if="dansUneChambre" nom="Chambre">
          <select v-model="chambreId" class="saisie" required>
            <option :value="undefined" disabled>Choisir…</option>
            <option v-for="l in programme.lignes" :key="l.chambre.id" :value="l.chambre.id">{{ l.chambre.nom }}</option>
          </select>
        </Champ>
        <template v-else>
          <div class="space-y-2">
            <Champ nom="Lieu">
              <input v-model="lieu" class="saisie" required maxlength="80" pattern=".*\S.*" placeholder="Couloir, réception…" />
            </Champ>
            <div class="flex flex-wrap gap-2">
              <button v-for="nom in LIEUX" :key="nom" type="button" class="puce" :aria-pressed="lieu.trim() === nom" @click="lieu = nom">{{ nom }}</button>
            </div>
          </div>
          <Champ nom="Étage (facultatif)">
            <select v-model="etageId" class="saisie">
              <option :value="null">Sans étage précis</option>
              <option v-for="e in etages" :key="e.id" :value="e.id">{{ e.libelle }}</option>
            </select>
          </Champ>
        </template>
      </template>
      <Champ nom="Que se passe-t-il ?">
        <input v-model="titre" class="saisie" required maxlength="140" pattern=".*\S.*" placeholder="Robinet qui fuit" />
      </Champ>
      <fieldset>
        <legend class="mb-1 text-sm font-medium">Type</legend>
        <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <label
            v-for="(c, cle) in CATEGORIES_INCIDENT"
            :key="cle"
            class="flex min-h-12 items-center gap-2 rounded-lg border border-trait px-3 text-sm font-medium has-checked:border-marine has-checked:bg-marine has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-focus"
          >
            <input v-model="categorie" type="radio" name="categorie" :value="cle" class="sr-only" />
            <component :is="c.icone" :size="18" class="shrink-0" aria-hidden="true" />{{ c.nom }}
          </label>
        </div>
      </fieldset>
      <fieldset>
        <legend class="mb-1 text-sm font-medium">Gravité</legend>
        <div class="grid grid-cols-3 gap-2">
          <label
            v-for="(g, cle) in GRAVITES"
            :key="cle"
            class="rounded-lg border border-trait px-2 py-2 text-center has-checked:border-marine has-checked:bg-marine has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-focus"
          >
            <input v-model="gravite" type="radio" name="gravite" :value="cle" class="sr-only" />
            <span class="block font-semibold">{{ g.nom }}</span>
            <span class="block text-xs leading-tight">{{ cle === 'bloquant' && !dansUneChambre ? 'Lieu inutilisable' : g.aide }}</span>
          </label>
        </div>
      </fieldset>
      <Champ nom="Détails (facultatif)">
        <textarea v-model="description" class="saisie" rows="2" maxlength="4000" />
      </Champ>
      <div class="flex flex-wrap gap-2">
        <span v-for="(photo, rang) in photos" :key="photo.apercu" class="relative">
          <img :src="photo.apercu" :alt="`Photo ${rang + 1}`" class="size-20 rounded-lg object-cover" />
          <button type="button" class="absolute -top-2 -right-2 grid size-8 place-items-center rounded-full bg-marine text-white" :aria-label="`Retirer la photo ${rang + 1}`" @click="retirer(rang)">
            <X :size="16" />
          </button>
        </span>
        <label class="btn h-20 has-focus-visible:outline-3 has-focus-visible:outline-focus">
          <Camera :size="20" aria-hidden="true" />{{ lecture ? 'Lecture…' : 'Photo' }}
          <input type="file" accept="image/*" multiple class="sr-only" @change="ajouterPhotos" />
        </label>
      </div>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal min-h-14 w-full text-lg" :disabled="lecture || envoi">Signaler</button>
    </form>
  </Feuille>
</template>
