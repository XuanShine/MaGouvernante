import type { Chambre, Fiche, Programme } from '../api/types'
import type { Operation } from '../hors-ligne/base'

/**
 * Ce que l'écran doit montrer : le dernier programme reçu, plus les actions faites sur ce téléphone et
 * pas encore confirmées. Les règles suivent celles du serveur (`services/fiches.py`), qui a toujours le
 * dernier mot : dès qu'il répond, sa version remplace celle-ci.
 */
export function projeter(programme: Programme, operations: Operation[]): Programme {
  const utiles = operations.filter((o) => o.etat === 'attente' && o.hotel_id === programme.hotel_id)
  if (!utiles.length) return programme

  const chambres = new Map(programme.chambres.map((c) => [c.id, { ...c }]))
  const fiches = new Map(programme.fiches.map((f) => [f.chambre_id, { ...f }]))
  for (const operation of utiles) {
    if (operation.chambre_id === null) continue // Un incident de couloir ne change aucune chambre.
    const chambre = chambres.get(operation.chambre_id)
    const fiche = fiches.get(operation.chambre_id)
    if (chambre && fiche) appliquer(operation, chambre, fiche, programme.jour)
  }
  for (const fiche of fiches.values()) {
    const prete = fiche.statut === 'prete' && !chambres.get(fiche.chambre_id)?.hors_service
    fiche.etat = prete ? 'pret' : 'non_pret'
  }
  return { ...programme, chambres: [...chambres.values()], fiches: [...fiches.values()] }
}

function appliquer(operation: Operation, chambre: Chambre, fiche: Fiche, jour: string) {
  // Un incident concerne la chambre, quel que soit le jour affiché.
  if (operation.nature === 'incident') {
    if (operation.incident_id !== undefined) return // Le serveur le compte déjà.
    fiche.incidents_ouverts += 1
    if (operation.corps.gravite === 'bloquant' && !chambre.hors_service) {
      chambre.hors_service = true
      chambre.hors_service_motif = operation.corps.titre
      chambre.hors_service_depuis = operation.effectue_le
    }
    return
  }
  if (operation.jour !== jour) return

  switch (operation.nature) {
    case 'note':
      fiche.note = operation.note
      break
    case 'scan':
      fiche.dernier_scan_le = operation.effectue_le
      break
    case 'transition':
      if (fiche.statut === operation.vers) break
      fiche.statut = operation.vers
      fiche.statut_depuis = operation.effectue_le
      if (operation.vers === 'a_controler' || operation.vers === 'prete') {
        fiche.fin_le ??= operation.effectue_le
      } else {
        fiche.debut_le = operation.vers === 'en_cours' ? operation.effectue_le : null
        fiche.fin_le = fiche.controle_le = fiche.controle_par = null
      }
  }
}
