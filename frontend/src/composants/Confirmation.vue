<script setup lang="ts">
import { ref, watch } from 'vue'
import Champ from './Champ.vue'
import Feuille from './Feuille.vue'
import { question } from './confirmation'

const texte = ref('')
watch(question, () => (texte.value = ''))
</script>

<template>
  <Feuille v-if="question" :titre="question.titre" @fermer="question?.repondre(null)">
    <form class="space-y-4" @submit.prevent="question.repondre(texte.trim())">
      <p v-if="question.texte">{{ question.texte }}</p>
      <Champ v-if="question.saisie" :nom="question.saisie">
        <textarea v-model="texte" class="saisie" rows="3" maxlength="500" />
      </Champ>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn" @click="question.repondre(null)">Annuler</button>
        <button class="btn" :class="question.danger ? 'btn-danger' : 'btn-principal'">{{ question.oui }}</button>
      </div>
    </form>
  </Feuille>
</template>
