<script setup lang="ts">
import { ArrowLeft } from 'lucide-vue-next'

defineProps<{ titre: string }>()
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <RouterLink to="/reglages" class="btn-icone -ml-2" aria-label="Retour aux réglages"><ArrowLeft /></RouterLink>
    <h1 class="flex-1 text-2xl font-semibold">{{ titre }}</h1>
    <slot />
  </div>
</template>
