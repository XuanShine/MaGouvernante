import type { FicheMenage, FicheModification, ProgrammePreparation, TypeMenage } from '../api/types'
import { memesPersonnes } from './repartition'

/** Ce qu'on choisit pour une chambre. Sans type, il n'y a rien à y faire : pas de fiche. */
export interface Saisie {
  type: TypeMenage | null
  heure_depart: string
  heure_arrivee: string
  note: string
  affecte_ids: number[]
}

export function saisieDe(fiche: FicheMenage | null | undefined): Saisie {
  return {
    type: fiche?.type ?? null,
    heure_depart: fiche?.heure_depart ?? '',
    heure_arrivee: fiche?.heure_arrivee ?? '',
    note: fiche?.note ?? '',
    affecte_ids: fiche?.affectes.map((p) => p.utilisateur_id) ?? [],
  }
}

/**
 * Seulement les champs qui diffèrent de ce qui a été lu : deux personnes peuvent préparer la même journée
 * sans effacer le travail l'une de l'autre. `null` s'il n'y a rien à envoyer.
 */
export function modification(avant: Saisie, apres: Saisie): FicheModification | null {
  if (apres.type === null) return null
  const m: FicheModification = {}
  if (apres.type !== avant.type) m.type = apres.type
  if (apres.heure_depart !== avant.heure_depart) m.heure_depart = apres.heure_depart || null
  if (apres.heure_arrivee !== avant.heure_arrivee) m.heure_arrivee = apres.heure_arrivee || null
  if (apres.note.trim() !== avant.note) m.note = apres.note.trim()
  if (!memesPersonnes(apres.affecte_ids, avant.affecte_ids)) m.affecte_ids = apres.affecte_ids
  return Object.keys(m).length ? m : null
}

/** Tout ce qui a changé sur l'écran « Préparer », prêt à envoyer en une fois. */
export function preparation(avant: Map<number, Saisie>, apres: Map<number, Saisie>) {
  const envoi = { fiches: [], supprimer: [] } as Required<ProgrammePreparation>
  for (const [chambre_id, saisie] of apres) {
    const initiale = avant.get(chambre_id) ?? saisieDe(null)
    if (saisie.type === null) {
      if (initiale.type !== null) envoi.supprimer.push(chambre_id)
      continue
    }
    const m = modification(initiale, saisie)
    if (m) envoi.fiches.push({ chambre_id, ...m })
  }
  return envoi
}
