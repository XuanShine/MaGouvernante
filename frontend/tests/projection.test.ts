import { describe, expect, it } from 'vitest'
import type { Action } from '../src/hors-ligne/base'
import { projeter } from '../src/domaine/projection'
import { fiche, operation, programme, vers } from './donnees'

const incident = (gravite: 'mineur' | 'bloquant'): Action => ({
  nature: 'incident',
  corps: { titre: 'Fuite', gravite },
  photos: [],
  photos_envoyees: 0,
})

describe('projeter', () => {
  it('rend le programme tel quel quand rien n’attend', () => {
    const p = programme([fiche(101)])
    expect(projeter(p, [])).toBe(p)
    expect(projeter(p, [operation(101, vers('en_cours', 'a_faire'), { etat: 'refusee' })])).toBe(p)
  })

  it('enchaîne plusieurs changements sans toucher au programme reçu', () => {
    const p = programme([fiche(101), fiche(102)])
    const vue = projeter(p, [
      operation(101, vers('en_cours', 'a_faire'), { effectue_le: '2026-03-10T09:00:00Z' }),
      operation(101, vers('a_controler', 'en_cours'), { effectue_le: '2026-03-10T09:25:00Z' }),
    ])
    expect(vue.fiches[0]).toMatchObject({
      statut: 'a_controler',
      debut_le: '2026-03-10T09:00:00Z',
      fin_le: '2026-03-10T09:25:00Z',
      etat: 'non_pret',
    })
    expect(vue.fiches[1].statut).toBe('a_faire')
    expect(p.fiches[0].statut).toBe('a_faire')
  })

  it('ne montre pas prête une chambre rendue inutilisable par un incident', () => {
    const p = programme([fiche(101, { statut: 'en_cours' })])
    const prete = operation(101, vers('prete', 'en_cours'))
    expect(projeter(p, [prete]).fiches[0].etat).toBe('pret')

    const vue = projeter(p, [prete, operation(101, incident('bloquant'))])
    expect(vue.fiches[0]).toMatchObject({ statut: 'prete', etat: 'non_pret', incidents_ouverts: 1 })
    expect(vue.chambres[0]).toMatchObject({ hors_service: true, hors_service_motif: 'Fuite' })
  })

  it('ne compte pas deux fois un incident dont seules les photos attendent', () => {
    const p = programme([fiche(101, { incidents_ouverts: 1 })])
    const enPartie = operation(101, { ...incident('mineur'), incident_id: 7 } as Action)
    expect(projeter(p, [enPartie]).fiches[0].incidents_ouverts).toBe(1)
  })

  it('ne change aucune chambre pour un incident hors chambre, même bloquant', () => {
    const p = programme([fiche(101)])
    expect(projeter(p, [operation(null, incident('bloquant'))])).toEqual(p)
  })

  it('ignore les actions d’un autre jour ou d’un autre hôtel', () => {
    const p = programme([fiche(101)])
    const vue = projeter(p, [
      operation(101, vers('en_cours', 'a_faire'), { jour: '2026-03-09' }),
      operation(101, vers('en_cours', 'a_faire'), { hotel_id: 2 }),
      operation(101, { nature: 'note', note: 'Bonjour' }),
    ])
    expect(vue.fiches[0]).toMatchObject({ statut: 'a_faire', note: 'Bonjour' })
  })
})
