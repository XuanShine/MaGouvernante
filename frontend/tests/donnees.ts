import type { Chambre, Fiche, Programme } from '../src/api/types'
import type { Action, NouvelleOperation, Operation } from '../src/hors-ligne/base'

export const JOUR = '2026-03-10'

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
    hors_service: false,
    hors_service_motif: null,
    hors_service_depuis: null,
    archivee: false,
  }
}

export function fiche(chambre_id: number, reste: Partial<Fiche> = {}): Fiche {
  return {
    chambre_id,
    jour: JOUR,
    categorie: 'depart',
    depart_fait: false,
    arrivee_faite: false,
    heure_depart: null,
    heure_arrivee: null,
    adultes: null,
    enfants: null,
    nom_client: null,
    etiquettes: [],
    consignes: '',
    prioritaire: false,
    source: 'manuel',
    statut: 'a_faire',
    statut_depuis: null,
    etat: 'non_pret',
    affectee_a: null,
    note: '',
    debut_le: null,
    fin_le: null,
    controle_le: null,
    controle_par: null,
    dernier_scan_le: null,
    incidents_ouverts: 0,
    ...reste,
  }
}

export function programme(fiches: Fiche[]): Programme {
  return {
    hotel_id: 1,
    jour: JOUR,
    curseur: 0,
    etages: [{ id: 1, numero: 1, libelle: '1er' }],
    chambres: fiches.map((f) => chambre(f.chambre_id)),
    fiches,
    affectables: [],
  }
}

let compteur = 0
export function nouvelle(chambre_id: number | null, action: Action, reste: Partial<NouvelleOperation> = {}): NouvelleOperation {
  compteur++
  return {
    ...action,
    cle: `cle-de-test-${compteur}`,
    utilisateur_id: 1,
    hotel_id: 1,
    chambre_id,
    emplacement: chambre_id === null ? 'Couloir' : `Chambre ${chambre_id}`,
    jour: JOUR,
    effectue_le: `${JOUR}T09:00:00.000Z`,
    etat: 'attente',
    ...reste,
  } as NouvelleOperation
}

export function operation(chambre_id: number | null, action: Action, reste: Partial<Operation> = {}): Operation {
  return { ...nouvelle(chambre_id, action), numero: ++compteur, ...reste } as Operation
}

export const vers = (vers: Fiche['statut'], depuis: Fiche['statut']): Action => ({
  nature: 'transition',
  vers,
  depuis,
  commentaire: '',
  jeton_pastille: null,
})
