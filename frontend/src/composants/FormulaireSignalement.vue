<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { messageDe } from '../api/client'
import { useAvis } from '../stores/avis'
import { useFile } from '../stores/file'
import { useProgramme } from '../stores/programme'
import Champ from './Champ.vue'
import Feuille from './Feuille.vue'
import SaisieSignalement from './SaisieSignalement.vue'
import { liberer, nouveauSaisi, pourEnvoi } from './brouillon'

const props = defineProps<{ chambreId?: number }>()
const emit = defineEmits<{ fermer: [] }>()
const programme = useProgramme()
const file = useFile()

/** `''` : pas encore choisi. `null` : ailleurs que dans une chambre. */
const ou = ref<number | null | ''>(props.chambreId ?? '')
const saisi = ref(nouveauSaisi())
const lecture = ref(false)
const envoi = ref(false)
const message = ref('')
const chambres = computed(() => programme.programme?.chambres ?? [])
const chambre = computed(() => chambres.value.find((c) => c.id === ou.value))
onUnmounted(() => liberer(saisi.value))

async function signaler() {
  if (!saisi.value.note.trim()) return void (message.value = 'Décrivez ce qui se passe.')
  if (envoi.value || (ou.value !== null && !chambre.value)) return
  envoi.value = true
  const action = { nature: 'signalement' as const, signalements: [pourEnvoi(saisi.value)], photos_envoyees: 0 }
  try {
    if (chambre.value) await file.faire(chambre.value, programme.aujourdhui, action)
    else await file.faire(null, programme.aujourdhui, action)
    useAvis().montrer(chambre.value ? `Signalé, chambre ${chambre.value.nom}` : 'Signalé')
    emit('fermer')
  } catch (erreur) {
    message.value = messageDe(erreur)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <Feuille :titre="props.chambreId && chambre ? `Signaler, chambre ${chambre.nom}` : 'Signaler'" @fermer="emit('fermer')">
    <form class="space-y-4" @submit.prevent="signaler">
      <Champ v-if="!props.chambreId" nom="Où ?">
        <select v-model="ou" class="saisie" required>
          <option value="" disabled>Choisir…</option>
          <option :value="null">Ailleurs que dans une chambre</option>
          <option v-for="c in chambres" :key="c.id" :value="c.id">Chambre {{ c.nom }}</option>
        </select>
      </Champ>
      <SaisieSignalement
        v-model="saisi"
        v-model:lecture="lecture"
        :aide="ou === null ? `Dites aussi où : couloir du 1er étage, réception, parking…` : undefined"
      />
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal min-h-14 w-full text-lg" :disabled="lecture || envoi">Signaler</button>
    </form>
  </Feuille>
</template>
