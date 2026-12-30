import { describe, expect, it } from 'vitest'
import { avecFiche, parUrgence } from '../src/domaine/lignes'
import { appliquer, enumerer, memesPersonnes, nomsCourts, presence } from '../src/domaine/repartition'
import { AUTRE, MOI, a, chambre, fiche } from './donnees'

describe('confier un étage', () => {
  it('dit qui est prévu dans toutes les chambres, une partie ou aucune', () => {
    const etage = [[1, 2], [1], [1]]
    expect([1, 2, 3].map((id) => presence(id, etage))).toEqual(['toutes', 'partie', 'aucune'])
    expect(presence(1, [])).toBe('aucune')
  })
  it('ajoute et retire sans toucher aux autres personnes', () => {
    const changement = { ajouter: [1, 3], retirer: [2] }
    expect([[1, 2], [4], []].map((ids) => appliquer(ids, changement))).toEqual([[1, 3], [4, 1, 3], [1, 3]])
  })
  it('compare sans tenir compte de l’ordre', () => {
    expect([memesPersonnes([1, 2], [2, 1]), memesPersonnes([1], [1, 2]), memesPersonnes([], [])]).toEqual([true, false, true])
  })
  it('nomme les personnes selon la place', () => {
    const personnes = (...noms: string[]) => noms.map((nom) => ({ nom }))
    expect(nomsCourts(personnes())).toBe('')
    expect(nomsCourts(personnes('Marie Dupont'))).toBe('Marie Dupont')
    expect(nomsCourts(personnes('Marie Dupont', 'Sophie Martin'))).toBe('Marie, Sophie')
    expect(nomsCourts(personnes('Marie Dupont', 'Marie Petit', 'Lina B'))).toBe('Marie Dupont, Marie Petit, Lina')
    expect(enumerer(['Marie Dupont', 'Sophie Martin'])).toBe('Marie Dupont et Sophie Martin')
  })
})

it('met en tête la chambre que je fais, pas celle qu’une autre personne est en train de faire', () => {
  const enCours = (auteur: typeof MOI) => ({ statut: 'en_cours' as const, menages: [{ id: 1, auteur, debut: a('09:00'), fin: null }] })
  const lignes = [
    fiche(101, enCours(AUTRE)),
    fiche(102, { heure_arrivee: '15:00' }),
    fiche(103, { heure_arrivee: '14:00' }),
    fiche(104, enCours(MOI)),
    fiche(105, { statut: 'a_refaire' }),
  ].map((f) => ({ chambre: chambre(f.chambre_id), fiche: f, signalements: [], enAttente: false }))
  expect(parUrgence(lignes.filter(avecFiche), MOI.utilisateur_id).map((l) => l.chambre.id)).toEqual([104, 105, 103, 102, 101])
})
