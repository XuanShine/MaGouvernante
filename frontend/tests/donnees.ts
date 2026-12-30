import type { Chambre, FicheMenage, Programme, Signalement } from '../src/api/types'
import type { Action, Brouillon, NouvelleOperation, Operation } from '../src/hors-ligne/base'

export const JOUR = '2026-03-10'
export const MOI = { utilisateur_id: 1, nom: 'Awa' }
export const AUTRE = { utilisateur_id: 2, nom: 'Lina' }
/** Un instant du jour de test, à l'heure donnée : `a('09:30')`. */
export const a = (heure: string) => `${JOUR}T${heure}:00.000Z`

export function chambre(id: number): Chambre {
  return {
    id,
    etage_id: 1,
    reference_externe: null,
    nom: String(id),
    ordre: 0,
    type: null,
    lits: null,
    capacite: null,
    equipements: [],
    notes: '',
    duree_recouche_min: null,
    duree_depart_min: null,
    archivee: false,
  }
}

export function fiche(chambre_id: number, reste: Partial<FicheMenage> = {}): FicheMenage {
  return {
    id: chambre_id + 1000,
    chambre_id,
    jour: JOUR,
    type: 'depart',
    heure_depart: null,
    heure_arrivee: null,
    affectes: [],
    note: '',
    parti: false,
    ne_pas_deranger: false,
    statut: 'a_faire',
    prete: false,
    menages: [],
    verifications: [],
    ...reste,
  }
}

export function signalement(id: number, reste: Partial<Signalement> = {}): Signalement {
  return {
    id,
    chambre_id: null,
    chambre_nom: null,
    note: `Signalement ${id}`,
    urgent: false,
    verification_id: null,
    photos: [],
    notes: [],
    auteur: AUTRE,
    cree_le: a('08:00'),
    resolu_le: null,
    resolu_par: null,
    ...reste,
  }
}

export function programme(fiches: FicheMenage[], reste: Partial<Programme> = {}): Programme {
  return {
    hotel_id: 1,
    jour: JOUR,
    curseur: 0,
    etages: [{ id: 1, numero: 1, libelle: '1er' }],
    chambres: fiches.map((f) => chambre(f.chambre_id)),
    fiches,
    signalements: [],
    affectables: [],
    ...reste,
  }
}

export const brouillon = (note: string, reste: Partial<Brouillon> = {}): Brouillon => ({ note, urgent: false, photos: [], ...reste })
export const signaler = (...signalements: Brouillon[]): Action => ({ nature: 'signalement', signalements, photos_envoyees: 0 })
export const verifier = (pret: boolean, note = '', signalements: Brouillon[] = []): Action => ({
  nature: 'verification',
  pret,
  note,
  signalements,
  photos_envoyees: 0,
})

let compteur = 0
export function nouvelle(chambre_id: number | null, action: Action, reste: Partial<NouvelleOperation> = {}): NouvelleOperation {
  compteur++
  return {
    ...action,
    cle: `cle-de-test-${compteur}`,
    utilisateur_id: MOI.utilisateur_id,
    hotel_id: 1,
    chambre_id,
    emplacement: chambre_id === null ? 'Hors chambre' : `Chambre ${chambre_id}`,
    jour: JOUR,
    effectue_le: a('09:00'),
    etat: 'attente',
    ...reste,
  } as NouvelleOperation
}

export function operation(chambre_id: number | null, action: Action, reste: Partial<Operation> = {}): Operation {
  return { ...nouvelle(chambre_id, action), numero: ++compteur, ...reste } as Operation
}
