<script setup lang="ts">
defineProps<{ nom: string; aide?: string; erreur?: string }>()
</script>

<template>
  <label class="block">
    <span class="mb-1 block text-sm font-medium">{{ nom }}</span>
    <slot />
    <span v-if="erreur" class="mt-1 block text-sm font-medium text-alerte">{{ erreur }}</span>
    <span v-else-if="aide" class="mt-1 block text-sm text-discret">{{ aide }}</span>
  </label>
</template>
