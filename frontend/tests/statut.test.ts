import { expect, it } from 'vitest'
import cas from '../../api/cas-statut.json'
import type { FicheMenage } from '../src/api/types'
import { estPrete, statutDe } from '../src/domaine/statut'
import { a } from './donnees'

// Les mêmes cas que `backend/tests/test_statut.py` : le téléphone et le serveur calculent pareil.
it.each(cas)('$nom', ({ type, ne_pas_deranger = false, menages = [], verifications = [], statut, prete }) => {
  const calcule = statutDe({
    type: type as FicheMenage['type'],
    ne_pas_deranger,
    menages: (menages as [string, string | null][]).map(([debut, fin]) => ({ debut: a(debut), fin: fin && a(fin) })),
    verifications: (verifications as [string, boolean][]).map(([cree_le, pret]) => ({ cree_le: a(cree_le), pret })),
  })
  expect(calcule).toBe(statut)
  expect(estPrete(calcule)).toBe(prete)
})
