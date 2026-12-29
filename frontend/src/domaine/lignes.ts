import type { Chambre, Etage, FicheMenage, StatutFiche } from '../api/types'
import type { Ligne, LigneAvecFiche } from '../stores/programme'

/** Minutes prévues pour cette chambre, ou 0 si rien n'est à faire ou si la durée n'est pas réglée. */
export function minutesPrevues(chambre: Chambre, fiche: FicheMenage): number {
  switch (fiche.type) {
    case 'recouche':
    case 'recouche_plus':
      return chambre.duree_recouche_min ?? 0
    case 'depart':
    case 'changement_chambre':
      return chambre.duree_depart_min ?? 0
    default:
      return 0
  }
}

export function parEtage<T extends { chambre: Chambre }>(etages: Etage[], lignes: T[]): { etage: Etage; lignes: T[] }[] {
  return [...etages]
    .sort((a, b) => a.numero - b.numero)
    .map((etage) => ({ etage, lignes: lignes.filter((l) => l.chambre.etage_id === etage.id) }))
    .filter((groupe) => groupe.lignes.length)
}

export const avecFiche = (l: Ligne): l is LigneAvecFiche => l.fiche !== null

/** Les personnes en train de faire la chambre. */
export const presents = (fiche: FicheMenage) => fiche.menages.flatMap((m) => (m.fin === null && m.auteur ? [m.auteur] : []))

const RANG: Partial<Record<StatutFiche, number>> = { a_refaire: 1, a_faire: 2, en_cours: 3, ne_pas_deranger: 4 }

/**
 * Ce que je fais, ce qui est à reprendre, puis la prochaine arrivée. À égalité, l'ordre des couloirs.
 * Une chambre qu'une autre personne est en train de faire passe après : je n'ai pas à y aller.
 */
export function parUrgence(lignes: LigneAvecFiche[], moi: number | null): LigneAvecFiche[] {
  const rang = (f: FicheMenage) => (presents(f).some((p) => p.utilisateur_id === moi) ? 0 : (RANG[f.statut] ?? 9))
  const cle = ({ fiche }: LigneAvecFiche) => `${rang(fiche)}${fiche.heure_arrivee ?? '99:99'}`
  return [...lignes].sort((a, b) => cle(a).localeCompare(cle(b)))
}

export function pluriel(nombre: number, mot: string): string {
  return `${nombre} ${mot}${nombre > 1 ? 's' : ''}`
}
