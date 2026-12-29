<script setup lang="ts">
import { X } from 'lucide-vue-next'
import { onMounted, useTemplateRef } from 'vue'

defineProps<{ titre: string; large?: boolean }>()
const emit = defineEmits<{ fermer: [] }>()
const dialogue = useTemplateRef('dialogue')
onMounted(() => dialogue.value?.showModal())
</script>

<template>
  <Teleport to="body">
    <dialog
      ref="dialogue"
      :aria-label="titre"
      class="mx-auto mt-auto mb-0 max-h-[92dvh] w-full max-w-none overflow-y-auto rounded-t-2xl bg-white text-encre backdrop:bg-marine-fonce/50 sm:mb-auto sm:rounded-2xl"
      :class="large ? 'sm:max-w-2xl' : 'sm:max-w-md'"
      @close="emit('fermer')"
    >
      <header class="sans-impression sticky top-0 z-10 flex items-center gap-2 border-b border-trait bg-white py-2 pr-2 pl-4">
        <h2 class="flex-1 text-lg font-semibold">{{ titre }}</h2>
        <button type="button" class="btn-icone" aria-label="Fermer" @click="dialogue?.close()"><X :size="22" /></button>
      </header>
      <div class="p-4 pb-[max(1rem,env(safe-area-inset-bottom))]"><slot /></div>
    </dialog>
  </Teleport>
</template>
