import { ref } from 'vue'

/** L'heure qu'il est, tenue à jour par `useProgramme().surveiller()` : ce qui dépend du jour change seul à minuit. */
export const horloge = ref(Date.now())
