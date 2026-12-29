import { describe, expect, it } from 'vitest'
import { decaler, duree, estUnJour, jourAPreparer, jourDans, jourLisible } from '../src/domaine/dates'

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
  it('prépare le jour même avant l’heure de planification, le lendemain à partir d’elle', () => {
    const le = (instant: string, planification = '18:00', fuseau = 'Europe/Paris') =>
      jourAPreparer(fuseau, planification, new Date(instant))
    expect(le('2026-12-29T16:59:00Z')).toBe('2026-12-29')
    expect(le('2026-12-29T17:00:00Z')).toBe('2026-12-30')
    expect(le('2026-12-29T22:59:00Z')).toBe('2026-12-30')
    // Passé minuit, le lendemain est devenu le jour même.
    expect(le('2026-12-29T23:30:00Z')).toBe('2026-12-30')
    expect(le('2026-12-29T08:29:00Z', '09:30')).toBe('2026-12-29')
    expect(le('2026-12-29T08:30:00Z', '09:30')).toBe('2026-12-30')
    expect(le('2026-12-29T17:00:00Z', '18:00', 'America/Guadeloupe')).toBe('2026-12-29')
  })
  it('refuse une adresse dont le jour n’existe pas', () => {
    expect(['2026-12-30', '0202-12-30', '2026-02-31', '30/12/2026', '2026-13-01', '', null, ['2026-12-30']].map(estUnJour)).toEqual([true, false, false, false, false, false, false, false])
  })
})
