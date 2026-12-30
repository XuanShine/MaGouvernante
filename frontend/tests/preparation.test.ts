import { describe, expect, it } from 'vitest'
import { type Saisie, preparation, saisieDe } from '../src/domaine/preparation'
import { AUTRE, fiche } from './donnees'

const vide = saisieDe(null)
const lue = saisieDe(fiche(101, { type: 'recouche', heure_depart: '10:00', note: 'Lit bébé', affectes: [AUTRE] }))
const envoi = (avant: Saisie, apres: Saisie) => preparation(new Map([[101, avant]]), new Map([[101, apres]]))

describe('preparation', () => {
  it('n’envoie rien quand rien n’a changé', () => {
    expect(envoi(vide, { ...vide })).toEqual({ fiches: [], supprimer: [] })
    expect(envoi(lue, { ...lue, note: 'Lit bébé ' })).toEqual({ fiches: [], supprimer: [] })
  })
  it('n’envoie que les champs changés, pour ne pas effacer le travail d’une autre personne', () => {
    expect(envoi(lue, { ...lue, type: 'depart', heure_depart: '' }).fiches).toEqual([{ chambre_id: 101, type: 'depart', heure_depart: null }])
    expect(envoi(lue, { ...lue, affecte_ids: [] }).fiches).toEqual([{ chambre_id: 101, affecte_ids: [] }])
    expect(envoi(lue, { ...lue, affecte_ids: [1, 2] }).fiches).toEqual([{ chambre_id: 101, affecte_ids: [1, 2] }])
  })
  it('crée une fiche dès qu’un type est choisi', () => {
    expect(envoi(vide, { ...vide, type: 'depart', heure_arrivee: '15:00' }).fiches).toEqual([{ chambre_id: 101, type: 'depart', heure_arrivee: '15:00' }])
  })
  it('sans type, retire la fiche qui existait et n’invente rien sinon', () => {
    expect(envoi(lue, { ...lue, type: null })).toEqual({ fiches: [], supprimer: [101] })
    expect(envoi(vide, { ...vide, note: 'Brouillon' })).toEqual({ fiches: [], supprimer: [] })
  })
})
