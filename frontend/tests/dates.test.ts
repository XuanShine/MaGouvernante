import { describe, expect, it } from 'vitest'
import { decaler, duree, jourDans, jourLisible } from '../src/domaine/dates'
import { jetonDansAdresse } from '../src/domaine/nfc'

describe('dates', () => {
  it('suit le fuseau de l’hôtel, pas celui du téléphone', () => {
    const instant = new Date('2026-07-01T22:30:00Z')
    expect(jourDans('Europe/Paris', instant)).toBe('2026-07-02')
    expect(jourDans('America/Guadeloupe', instant)).toBe('2026-07-01')
  })
  it('décale par-dessus un changement d’heure et une fin de mois', () => {
    expect(decaler('2026-03-28', 1)).toBe('2026-03-29')
    expect(decaler('2026-03-29', 1)).toBe('2026-03-30')
    expect(decaler('2026-03-01', -1)).toBe('2026-02-28')
  })
  it('se lit naturellement', () => {
    expect(jourLisible('2026-03-11', '2026-03-10')).toBe('Demain')
    expect(jourLisible('2026-03-15', '2026-03-10')).toBe('dimanche 15 mars')
    expect([duree(45), duree(60), duree(125)]).toEqual(['45 min', '1 h', '2 h 05'])
  })
})

it('reconnaît l’adresse d’une pastille', () => {
  expect(jetonDansAdresse('https://menage.example/t/aB3_-x')).toBe('aB3_-x')
  expect(jetonDansAdresse('https://menage.example/chambres/3')).toBeNull()
})
