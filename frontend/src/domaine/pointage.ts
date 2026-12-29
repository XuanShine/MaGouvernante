import type { Pointage } from '../api/types'
import { jourDans } from './dates'

/** Même règle que `pointe_aujourd_hui` sur le serveur : une arrivée d'hier ne compte plus. */
export function estPresent(dernier: Pointage | null, fuseau: string, maintenant: number): boolean {
  return dernier?.type === 'in' && jourDans(fuseau, new Date(dernier.instant)) === jourDans(fuseau, maintenant)
}
