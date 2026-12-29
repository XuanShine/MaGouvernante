import { expect, it } from 'vitest'
import type { Pointage } from '../src/api/types'
import { estPresent } from '../src/domaine/pointage'

const pointage = (type: Pointage['type'], instant: string): Pointage => ({
  id: 1,
  auteur: { utilisateur_id: 1, nom: 'Lina' },
  type,
  instant,
})
const a = (instant: string) => Date.parse(instant)

it('est présent entre son arrivée et son départ, le jour même', () => {
  const arrivee = pointage('in', '2026-12-29T07:00:00Z')
  expect(estPresent(null, 'Europe/Paris', a('2026-12-29T08:00:00Z'))).toBe(false)
  expect(estPresent(arrivee, 'Europe/Paris', a('2026-12-29T08:00:00Z'))).toBe(true)
  expect(estPresent(pointage('out', '2026-12-29T07:30:00Z'), 'Europe/Paris', a('2026-12-29T08:00:00Z'))).toBe(false)
})

it('doit pointer de nouveau à minuit, à l’heure de l’hôtel', () => {
  const arrivee = pointage('in', '2026-12-29T07:00:00Z')
  expect(estPresent(arrivee, 'Europe/Paris', a('2026-12-29T22:59:00Z'))).toBe(true)
  expect(estPresent(arrivee, 'Europe/Paris', a('2026-12-29T23:01:00Z'))).toBe(false)
  expect(estPresent(arrivee, 'America/Guadeloupe', a('2026-12-29T23:01:00Z'))).toBe(true)
})
