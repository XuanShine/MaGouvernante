import type { Chambre, Etage, Fiche } from '../api/types'
import type { Ligne } from '../stores/programme'

/** Minutes prévues pour cette chambre, ou 0 si rien n'est à faire ou si la durée n'est pas réglée. */
export function minutesPrevues(chambre: Chambre, fiche: Fiche): number {
  if (chambre.hors_service || fiche.categorie === 'libre' || fiche.categorie === 'bloquee') return 0
  return (fiche.categorie === 'recouche' ? chambre.duree_recouche_min : chambre.duree_depart_min) ?? 0
}

export function parEtage(etages: Etage[], lignes: Ligne[]): { etage: Etage; lignes: Ligne[] }[] {
  return [...etages]
    .sort((a, b) => a.numero - b.numero)
    .map((etage) => ({ etage, lignes: lignes.filter((l) => l.chambre.etage_id === etage.id) }))
    .filter((groupe) => groupe.lignes.length)
}

/** Les chambres prioritaires d'abord ; le reste garde l'ordre des couloirs. */
export function parPriorite(lignes: Ligne[]): Ligne[] {
  return [...lignes].sort((a, b) => Number(b.fiche.prioritaire) - Number(a.fiche.prioritaire))
}
