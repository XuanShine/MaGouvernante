import type { FicheMenage, Personne, Programme, Signalement } from '../api/types'
import type { Brouillon, Operation } from '../hors-ligne/base'
import { estPrete, statutDe } from './statut'

/**
 * Ce que l'écran doit montrer : le dernier programme reçu, plus les actions faites sur ce téléphone et
 * pas encore confirmées. Les règles suivent celles du serveur (`services/fiches.py`), qui a toujours le
 * dernier mot : dès qu'il répond, sa version remplace celle-ci.
 *
 * Une action peut déjà figurer dans le programme reçu, si sa réponse s'est perdue ou arrive à l'instant :
 * l'appliquer une seconde fois ne doit rien changer.
 *
 * Ce qui vient d'ici porte un identifiant négatif.
 */
export function projeter(programme: Programme, operations: Operation[], moi: Personne): Programme {
  const utiles = operations.filter((o) => o.etat === 'attente' && o.hotel_id === programme.hotel_id)
  if (!utiles.length) return programme

  const fiches = new Map(programme.fiches.map((f) => [f.chambre_id, f]))
  const signalements = [...programme.signalements]
  for (const operation of utiles) {
    if (operation.nature === 'signalement' || operation.nature === 'verification') {
      operation.signalements.forEach((brouillon, rang) => {
        const nom = programme.chambres.find((c) => c.id === operation.chambre_id)?.nom ?? null
        const nouveau = enAttente(operation, brouillon, rang, nom, moi)
        if (!signalements.some((s) => memeSignalement(s, nouveau))) signalements.unshift(nouveau)
      })
    }
    const fiche = operation.chambre_id === null ? undefined : fiches.get(operation.chambre_id)
    if (fiche && operation.nature !== 'signalement' && operation.jour === programme.jour) {
      const faits = appliquer(operation, fiche, moi)
      const statut = statutDe(faits)
      fiches.set(fiche.chambre_id, { ...faits, statut, prete: estPrete(statut) })
    }
  }
  signalements.sort((a, b) => Number(b.urgent) - Number(a.urgent))
  return { ...programme, fiches: [...fiches.values()], signalements }
}

function appliquer(operation: Operation, fiche: FicheMenage, moi: Personne): FicheMenage {
  const quand = operation.effectue_le
  const apres = (instant: string) => Date.parse(instant) > Date.parse(quand)
  const miens = fiche.menages.filter((m) => m.auteur?.utilisateur_id === moi.utilisateur_id)
  const ouvert = miens.find((m) => m.fin === null)

  switch (operation.nature) {
    case 'cocher':
      return { ...fiche, ...operation.champs }
    case 'commencer':
      if (ouvert || miens.some((m) => memeInstant(m.debut, quand))) return fiche
      return { ...fiche, menages: [...fiche.menages, { id: -operation.numero, auteur: moi, debut: quand, fin: null }] }
    case 'finir': {
      const mien = ouvert ?? miens.at(-1)
      if (!mien || (mien.fin !== null && !apres(mien.fin))) return fiche
      const fin = apres(mien.debut) ? mien.debut : quand
      return { ...fiche, menages: fiche.menages.map((m) => (m === mien ? { ...m, fin } : m)) }
    }
    case 'annuler':
      return { ...fiche, menages: fiche.menages.filter((m) => m !== ouvert) }
    case 'verification': {
      const menages = fiche.menages.map((m) => (m.fin === null && !apres(m.debut) ? { ...m, fin: quand } : m))
      if (fiche.verifications.some((v) => memeInstant(v.cree_le, quand))) return { ...fiche, menages }
      const { pret, note } = operation
      const verification = { id: -operation.numero, auteur: moi, cree_le: quand, pret, note, signalement_ids: [] }
      return { ...fiche, menages, verifications: [...fiche.verifications, verification] }
    }
    default:
      return fiche
  }
}

function enAttente(
  { numero, chambre_id, effectue_le }: Operation,
  { note, urgent }: Brouillon,
  rang: number,
  chambre_nom: string | null,
  auteur: Personne,
): Signalement {
  return {
    id: -(numero * 100 + rang),
    chambre_id,
    chambre_nom,
    note,
    urgent,
    verification_id: null,
    photos: [],
    notes: [],
    auteur,
    cree_le: effectue_le,
    resolu_le: null,
    resolu_par: null,
  }
}

const memeInstant = (a: string, b: string) => Date.parse(a) === Date.parse(b)
const memeSignalement = (a: Signalement, b: Signalement) =>
  memeInstant(a.cree_le, b.cree_le) && a.chambre_id === b.chambre_id && a.note === b.note
