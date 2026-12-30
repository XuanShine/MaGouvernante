import { describe, expect, it } from 'vitest'
import { deplacer, ranger, rangApres } from '../src/domaine/rangement'

describe('ranger à la main', () => {
  const liste = ['a', 'b', 'c', 'd']

  it('déplace vers la droite, vers la gauche, ou nulle part', () => {
    expect(deplacer(liste, 0, 2)).toEqual(['b', 'c', 'a', 'd'])
    expect(deplacer(liste, 3, 0)).toEqual(['d', 'a', 'b', 'c'])
    expect(deplacer(liste, 1, 1)).toEqual(liste)
  })

  it('annonce pendant le geste la place que chacun aura ensuite', () => {
    for (let de = 0; de < liste.length; de++)
      for (let vers = 0; vers < liste.length; vers++) {
        const apres = deplacer(liste, de, vers)
        expect(liste.map((x, rang) => apres[rangApres(rang, de, vers)] === x)).not.toContain(false)
      }
  })

  it('laisse les éléments non cités à la suite, dans leur ordre', () => {
    const chambres = [5, 6, 7, 8].map((id) => ({ id }))
    expect(ranger(chambres, [7, 5]).map((c) => c.id)).toEqual([7, 5, 6, 8])
  })
})
