import { defineStore } from 'pinia'
import { computed, shallowRef, watch } from 'vue'
import type { Chambre, FicheMenage } from '../api/types'
import {
  type Action,
  type ActionSignalement,
  type NouvelleOperation,
  type Operation,
  ajouterOperation,
  baseBloquee,
  listerOperations,
  retirerOperation,
} from '../hors-ligne/base'
import { envoyer, viderFile } from '../hors-ligne/file'
import { useAvis } from './avis'
import { useSession } from './session'

const PREMIER_ESSAI_MS = 5_000
const DERNIER_ESSAI_MS = 60_000

/** Un seul onglet envoie à la fois. */
async function chacunSonTour<T>(action: () => Promise<T>): Promise<T> {
  return navigator.locks ? await navigator.locks.request('mg-file', action) : await action()
}

/** `randomUUID` n'existe qu'en HTTPS ; un essai en HTTP sur le réseau local doit aussi fonctionner. */
function nouvelleCle(): string {
  if (crypto.randomUUID) return crypto.randomUUID()
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (o) => o.toString(16).padStart(2, '0')).join('')
}

/** Toutes les actions de terrain passent par ici, en ligne comme hors ligne. */
export const useFile = defineStore('file', () => {
  const session = useSession()
  const avis = useAvis()
  const operations = shallowRef<Operation[]>([])
  const enAttente = computed(() => operations.value.filter((o) => o.etat === 'attente'))
  const refusees = computed(() => operations.value.filter((o) => o.etat === 'refusee'))

  let surReponse: (operation: Operation, fiche: FicheMenage | null) => unknown = () => {}
  let enCours = false
  let aRefaire = false
  let delai = PREMIER_ESSAI_MS
  let minuterie: ReturnType<typeof setTimeout> | undefined

  async function relire() {
    const id = session.utilisateurId
    const lues = id === null ? [] : await listerOperations(id).catch(() => [])
    if (id === session.utilisateurId) operations.value = lues
  }

  async function vider() {
    if (enCours) {
      aRefaire = true
      return
    }
    enCours = true
    clearTimeout(minuterie)
    let reste = false
    try {
      do {
        aRefaire = false
        const id = session.utilisateurId
        if (id === null || session.doitPointer) return
        reste = await chacunSonTour(() =>
          viderFile(id, envoyer, {
            surReussite: (operation, fiche) => surReponse(operation, fiche),
            surRefus: (operation) =>
              avis.montrer(`${operation.emplacement} : ${operation.erreur ?? 'action refusée'}`, 'erreur'),
          }),
        )
        await relire()
      } while (aRefaire)
    } catch (erreur) {
      console.error('File hors ligne', erreur)
      reste = true
    } finally {
      enCours = false
    }
    delai = reste ? Math.min(delai * 2, DERNIER_ESSAI_MS) : PREMIER_ESSAI_MS
    if (reste) minuterie = setTimeout(vider, delai)
  }

  type UneChambre = Pick<Chambre, 'id' | 'nom'>

  /**
   * Enregistre l'action sur le téléphone, puis l'envoie. Rejette seulement si l'enregistrement échoue.
   * Un signalement peut se faire hors d'une chambre : sa note dit alors où.
   */
  async function faire(chambre: UneChambre, jour: string, action: Action): Promise<void>
  async function faire(chambre: null, jour: string, action: ActionSignalement): Promise<void>
  async function faire(chambre: UneChambre | null, jour: string, action: Action): Promise<void> {
    if (session.utilisateurId === null || !session.hotel) throw new Error('Aucune session')
    const operation = await ajouterOperation({
      ...action,
      cle: nouvelleCle(),
      utilisateur_id: session.utilisateurId,
      hotel_id: session.hotel.id,
      chambre_id: chambre?.id ?? null,
      emplacement: chambre ? `Chambre ${chambre.nom}` : 'Hors chambre',
      jour,
      effectue_le: new Date().toISOString(),
      etat: 'attente',
    } as NouvelleOperation)
    operations.value = [...operations.value, operation]
    void vider()
  }

  async function oublier(operation: Operation) {
    await retirerOperation(operation.numero)
    await relire()
  }

  watch(
    [() => session.utilisateurId, baseBloquee, () => session.doitPointer],
    async () => {
      operations.value = []
      await relire()
      void vider()
    },
    { immediate: true },
  )

  return {
    operations,
    enAttente,
    refusees,
    faire,
    vider,
    oublier,
    quandReponse: (action: typeof surReponse) => (surReponse = action),
  }
})
