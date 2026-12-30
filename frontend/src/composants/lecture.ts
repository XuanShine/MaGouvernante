import { type Ref, onMounted, ref, shallowRef, watch } from 'vue'
import { messageDe } from '../api/client'
import { useSession } from '../stores/session'

/** Lit une donnée de l'hôtel affiché, et la relit si l'on change d'hôtel. */
export function useLecture<T>(lire: (hotelId: number) => Promise<T>) {
  const session = useSession()
  const donnees = shallowRef<T | null>(null) as Ref<T | null>
  const erreur = ref('')

  async function relire() {
    const id = session.hotel?.id
    if (id === undefined) return
    try {
      const lues = await lire(id)
      if (id !== session.hotel?.id) return
      donnees.value = lues
      erreur.value = ''
    } catch (e) {
      erreur.value = messageDe(e)
    }
  }
  onMounted(relire)
  watch(
    () => session.hotel?.id,
    () => {
      donnees.value = null
      void relire()
    },
  )
  return { donnees, erreur, relire }
}
