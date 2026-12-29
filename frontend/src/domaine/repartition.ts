import type { Personne } from '../api/types'

/** Qui ajouter et qui retirer, sur une ou plusieurs chambres. Les autres personnes prévues restent. */
export interface Changement {
  ajouter: number[]
  retirer: number[]
}

/** Prévue dans toutes les chambres concernées, dans une partie, ou dans aucune. */
export type Presence = 'toutes' | 'partie' | 'aucune'

export function presence(id: number, chambres: number[][]): Presence {
  const nombre = chambres.filter((ids) => ids.includes(id)).length
  if (!nombre) return 'aucune'
  return nombre === chambres.length ? 'toutes' : 'partie'
}

export function appliquer(ids: number[], { ajouter, retirer }: Changement): number[] {
  return [...new Set([...ids, ...ajouter])].filter((id) => !retirer.includes(id))
}

export const memesPersonnes = (a: number[], b: number[]) => a.length === b.length && a.every((id) => b.includes(id))

/** « Marie Dupont », mais « Marie, Sophie » à plusieurs : la place manque. */
export function nomsCourts(personnes: Pick<Personne, 'nom'>[]): string {
  const prenoms = personnes.map((p) => p.nom.split(' ')[0])
  const seul = (prenom: string) => prenoms.filter((p) => p === prenom).length === 1
  if (personnes.length === 1) return personnes[0].nom
  return personnes.map((p, i) => (seul(prenoms[i]) ? prenoms[i] : p.nom)).join(', ')
}

const LISTE = new Intl.ListFormat('fr', { type: 'conjunction' })
/** « Marie Dupont et Sophie Martin ». */
export const enumerer = (noms: string[]) => LISTE.format(noms)
