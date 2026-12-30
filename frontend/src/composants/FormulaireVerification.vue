<script setup lang="ts">
import { Plus, Trash2 } from 'lucide-vue-next'
import { onUnmounted, ref } from 'vue'
import { messageDe } from '../api/client'
import { useAvis } from '../stores/avis'
import { useFile } from '../stores/file'
import type { LigneAvecFiche } from '../stores/programme'
import Champ from './Champ.vue'
import Feuille from './Feuille.vue'
import SaisieSignalement from './SaisieSignalement.vue'
import { liberer, nouveauSaisi, pourEnvoi } from './brouillon'

const props = defineProps<{ ligne: LigneAvecFiche; pret: boolean }>()
const emit = defineEmits<{ fermer: [] }>()
const file = useFile()

const pret = ref(props.pret)
const note = ref('')
const saisis = ref<ReturnType<typeof nouveauSaisi>[]>([])
const lecture = ref(false)
const envoi = ref(false)
const message = ref('')
onUnmounted(() => saisis.value.forEach(liberer))

function retirer(rang: number) {
  liberer(saisis.value[rang])
  saisis.value.splice(rang, 1)
}

async function verifier() {
  if (saisis.value.some((s) => !s.note.trim())) return void (message.value = 'Décrivez chaque signalement, ou retirez-le.')
  if (envoi.value) return
  envoi.value = true
  const { chambre, fiche } = props.ligne
  try {
    await file.faire(chambre, fiche.jour, {
      nature: 'verification',
      pret: pret.value,
      note: note.value.trim(),
      signalements: saisis.value.map(pourEnvoi),
      photos_envoyees: 0,
    })
    useAvis().montrer(`Chambre ${chambre.nom} : ${pret.value ? 'prête' : 'à refaire'}`)
    emit('fermer')
  } catch (erreur) {
    message.value = messageDe(erreur)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <Feuille :titre="`Vérifier la chambre ${ligne.chambre.nom}`" @fermer="emit('fermer')">
    <form class="space-y-4" @submit.prevent="verifier">
      <div class="grid grid-cols-2 gap-2" role="radiogroup" aria-label="Résultat">
        <label
          v-for="choix in [true, false]"
          :key="String(choix)"
          class="flex min-h-14 items-center justify-center rounded-lg border border-trait px-3 text-center text-lg font-semibold has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-focus"
          :class="choix ? 'has-checked:border-prete has-checked:bg-prete' : 'has-checked:border-alerte has-checked:bg-alerte'"
        >
          <input v-model="pret" type="radio" name="pret" :value="choix" class="sr-only" />{{ choix ? 'Prête' : 'À refaire' }}
        </label>
      </div>
      <Champ :nom="pret ? 'Note (facultatif)' : 'Ce qui est à reprendre'">
        <textarea v-model="note" class="saisie" rows="2" maxlength="2000" />
      </Champ>

      <section v-for="(_, rang) in saisis" :key="rang" class="rounded-xl border border-trait p-3">
        <div class="mb-2 flex items-center">
          <h3 class="flex-1 font-semibold">Signalement{{ saisis.length > 1 ? ` ${rang + 1}` : '' }}</h3>
          <button type="button" class="btn-icone text-alerte" :aria-label="`Retirer le signalement ${rang + 1}`" @click="retirer(rang)"><Trash2 :size="19" /></button>
        </div>
        <SaisieSignalement v-model="saisis[rang]" v-model:lecture="lecture" />
      </section>
      <button type="button" class="btn w-full" @click="saisis.push(nouveauSaisi())"><Plus :size="19" />Ajouter un signalement</button>

      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal min-h-14 w-full text-lg" :disabled="lecture || envoi">Enregistrer</button>
    </form>
  </Feuille>
</template>
