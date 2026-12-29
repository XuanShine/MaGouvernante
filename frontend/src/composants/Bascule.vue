<script setup lang="ts">
defineProps<{ nom: string; aide?: string; disabled?: boolean }>()
const valeur = defineModel<boolean>({ required: true })
</script>

<template>
  <label class="flex min-h-11 items-center gap-3 py-1.5">
    <span class="flex-1">
      <span class="block font-medium">{{ nom }}</span>
      <span v-if="aide" class="block text-sm text-discret">{{ aide }}</span>
    </span>
    <input v-model="valeur" type="checkbox" role="switch" class="peer sr-only" :disabled />
    <span
      aria-hidden="true"
      class="relative h-7 w-12 shrink-0 rounded-full bg-[#8a96ab] transition-colors peer-checked:bg-prete peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-focus peer-disabled:opacity-50 after:absolute after:top-1 after:left-1 after:size-5 after:rounded-full after:bg-white after:transition-transform peer-checked:after:translate-x-5"
    />
  </label>
</template>
