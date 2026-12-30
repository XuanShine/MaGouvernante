import createClient from 'openapi-fetch'
import { ref } from 'vue'
import type { paths } from './schema'
import type { CodeErreur, Probleme } from './types'

const DELAI_MS = 20_000
const DELAI_PHOTO_MS = 90_000

/** Le serveur a répondu, et il a refusé. */
export class ErreurApi extends Error {
  constructor(
    readonly status: number,
    readonly probleme: Partial<Probleme>,
  ) {
    super(probleme.detail ?? 'Le serveur a rencontré un problème. Réessayez dans un instant.')
  }

  get code(): CodeErreur {
    return this.probleme.code ?? 'erreur_interne'
  }
}

/** Pas de réponse exploitable : réseau coupé, délai dépassé, page d'un portail Wi-Fi… */
export class ErreurReseau extends Error {
  constructor() {
    super('Le serveur est injoignable. Vérifiez la connexion.')
  }
}

/** Dernière nouvelle du serveur. Plus fiable que `navigator.onLine`, qui ne connaît que le Wi-Fi. */
export const joignable = ref(true)

export const api = createClient<paths>({
  baseUrl: '/api/v1',
  credentials: 'same-origin',
  fetch: (requete) =>
    fetch(requete, {
      signal: AbortSignal.timeout(requete.url.endsWith('/photos') ? DELAI_PHOTO_MS : DELAI_MS),
    }),
})

const reactions: Partial<Record<CodeErreur, () => void>> = {}
/** Pour un refus qui concerne toute l'application, quel que soit l'appel qui l'a reçu. */
export function quandRefus(code: CodeErreur, action: () => void) {
  reactions[code] = action
}

type Reponse<T> = { data?: T; error?: unknown; response: Response }

/** Attend un appel et renvoie ses données, ou lève `ErreurApi` / `ErreurReseau`. */
export async function obtenir<T>(appel: Promise<Reponse<T>>): Promise<T> {
  let reponse: Reponse<T>
  try {
    reponse = await appel
  } catch {
    joignable.value = false
    throw new ErreurReseau()
  }
  const { response, data, error } = reponse
  // Un relais (proxy, tunnel) répond à la place du serveur quand celui-ci est arrêté.
  joignable.value = ![502, 503, 504].includes(response.status)
  if (response.ok) return data as T

  const probleme = error && typeof error === 'object' ? (error as Partial<Probleme>) : {}
  if (probleme.code) reactions[probleme.code]?.()
  throw new ErreurApi(response.status, probleme)
}

export function messageDe(erreur: unknown): string {
  if (erreur instanceof ErreurApi || erreur instanceof ErreurReseau) return erreur.message
  console.error(erreur)
  return "L'action n'a pas abouti."
}
