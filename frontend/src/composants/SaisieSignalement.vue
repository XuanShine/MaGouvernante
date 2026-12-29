<script setup lang="ts">
import { Camera, X } from 'lucide-vue-next'
import { ref } from 'vue'
import { reduirePhoto } from '../hors-ligne/photo'
import Bascule from './Bascule.vue'
import Champ from './Champ.vue'
import type { Saisi } from './brouillon'

defineProps<{ aide?: string }>()
const saisi = defineModel<Saisi>({ required: true })
const lecture = defineModel<boolean>('lecture', { default: false })
const message = ref('')

async function ajouterPhotos(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  lecture.value = true
  message.value = ''
  for (const fichier of champ.files ?? []) {
    try {
      const blob = await reduirePhoto(fichier)
      saisi.value.photos.push({ blob, apercu: URL.createObjectURL(blob) })
    } catch {
      message.value = `« ${fichier.name} » n'est pas une photo lisible.`
    }
  }
  champ.value = ''
  lecture.value = false
}
function retirer(rang: number) {
  const [photo] = saisi.value.photos.splice(rang, 1)
  URL.revokeObjectURL(photo.apercu)
}
</script>

<template>
  <div class="space-y-4">
    <Champ nom="Que se passe-t-il ?" :aide>
      <textarea v-model="saisi.note" class="saisie" rows="3" required maxlength="2000" placeholder="Le robinet du lavabo fuit" />
    </Champ>
    <Bascule v-model="saisi.urgent" nom="Urgent" />
    <div class="flex flex-wrap gap-2">
      <span v-for="(photo, rang) in saisi.photos" :key="photo.apercu" class="relative">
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
  </div>
</template>
