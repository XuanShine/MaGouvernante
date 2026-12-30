import { ref } from 'vue'
import { ErreurApi, messageDe } from '../api/client'

/** État d'un formulaire envoyé directement au serveur : en cours, message, champs refusés. */
export function useEnvoi() {
  const enCours = ref(false)
  const message = ref('')
  const champs = ref<Record<string, string>>({})

  async function envoyer(action: () => Promise<unknown>): Promise<boolean> {
    if (enCours.value) return false
    enCours.value = true
    message.value = ''
    champs.value = {}
    try {
      await action()
      return true
    } catch (erreur) {
      const refuses = erreur instanceof ErreurApi ? erreur.probleme.erreurs : undefined
      if (refuses?.length) champs.value = Object.fromEntries(refuses.map((e) => [e.champ, e.message]))
      message.value = refuses?.length ? 'Certains champs sont à corriger.' : messageDe(erreur)
      return false
    } finally {
      enCours.value = false
    }
  }
  return { enCours, message, champs, envoyer }
}
