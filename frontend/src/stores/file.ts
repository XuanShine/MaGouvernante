import { defineStore } from 'pinia'
import { computed, shallowRef, watch } from 'vue'
import type { Chambre, Fiche } from '../api/types'
import {
  type Action,
  type NouvelleOperation,
  type Operation,
  type Signalement,
  ajouterOperation,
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

  let surFiche: (operation: Operation, fiche: Fiche | null) => void = () => {}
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
        if (id === null) return
        reste = await chacunSonTour(() =>
          viderFile(id, envoyer, {
            // La réponse du serveur est affichée avant de retirer l'opération : pas de retour en arrière visible.
            surReussite: (operation, fiche) => surFiche(operation, fiche),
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
   * Un incident hors chambre donne son emplacement, en toutes lettres, à la place de la chambre.
   * Renvoie l'emplacement, tel qu'on l'affiche.
   */
  async function faire(ou: UneChambre, jour: string, action: Action): Promise<string>
  async function faire(ou: string, jour: string, action: Signalement): Promise<string>
  async function faire(ou: UneChambre | string, jour: string, action: Action): Promise<string> {
    if (session.utilisateurId === null || !session.hotel) throw new Error('Aucune session')
    const operation = await ajouterOperation({
      ...action,
      cle: nouvelleCle(),
      utilisateur_id: session.utilisateurId,
      hotel_id: session.hotel.id,
      chambre_id: typeof ou === 'string' ? null : ou.id,
      emplacement: typeof ou === 'string' ? ou : `Chambre ${ou.nom}`,
      jour,
      effectue_le: new Date().toISOString(),
      etat: 'attente',
    } as NouvelleOperation)
    operations.value = [...operations.value, operation]
    void vider()
    return operation.emplacement
  }

  async function oublier(operation: Operation) {
    await retirerOperation(operation.numero)
    await relire()
  }

  watch(
    () => session.utilisateurId,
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
    quandFicheRecue: (action: typeof surFiche) => (surFiche = action),
  }
})
