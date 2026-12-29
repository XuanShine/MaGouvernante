import {
  Ban,
  Bath,
  BedDouble,
  CheckCheck,
  CircleDashed,
  ClipboardCheck,
  DoorClosed,
  KeyRound,
  Lightbulb,
  Moon,
  Shirt,
  Snowflake,
  Sparkles,
  Wrench,
} from 'lucide-vue-next'
import type { Component } from 'vue'
import type {
  CategorieIncident,
  CategorieMenage,
  Evenement,
  Fiche,
  GraviteIncident,
  RoleAcces,
  StatutIncident,
  StatutMenage,
} from '../api/types'

interface Apparence {
  nom: string
  icone: Component
  /** Couleurs de l'étiquette de porte. */
  plein: string
}

export const STATUTS: Record<StatutMenage, Apparence> = {
  a_faire: { nom: 'À faire', icone: CircleDashed, plein: 'bg-white text-marine' },
  en_cours: { nom: 'En cours', icone: Sparkles, plein: 'bg-en-cours text-white' },
  a_controler: {
    nom: 'À contrôler',
    icone: ClipboardCheck,
    plein: 'bg-a-controler text-white',
  },
  prete: { nom: 'Prête', icone: CheckCheck, plein: 'bg-prete text-white' },
  ne_pas_deranger: {
    nom: 'Ne pas déranger',
    icone: Moon,
    plein: 'bg-ne-pas-deranger text-white',
  },
  refus_recouche: { nom: 'Refus client', icone: Ban, plein: 'bg-refus text-white' },
}

/** Le bouton dit ce qu'il fait, selon le statut de départ. */
export function verbe(depuis: StatutMenage, vers: StatutMenage): string {
  switch (vers) {
    case 'en_cours':
      return 'Commencer'
    case 'a_controler':
      return 'Terminer'
    case 'prete':
      return depuis === 'a_controler' ? 'Valider la chambre' : 'Marquer prête'
    case 'a_faire':
      return depuis === 'a_controler' ? 'À refaire' : 'Remettre à faire'
    case 'ne_pas_deranger':
      return 'Ne pas déranger'
    case 'refus_recouche':
      return 'Le client refuse'
  }
}

export const CATEGORIES: Record<CategorieMenage, string> = {
  enchainement: 'Départ + arrivée',
  depart: 'Départ',
  arrivee: 'Arrivée',
  recouche: 'Recouche',
  libre: 'Libre',
  bloquee: 'Bloquée',
}

export const ROLES: Record<RoleAcces, string> = {
  admin: 'Direction',
  gouvernante: 'Gouvernante',
  femme_de_menage: 'Ménage',
  maintenance: 'Maintenance',
  pms: 'Logiciel de réception',
}

export const CATEGORIES_INCIDENT: Record<CategorieIncident, { nom: string; icone: Component }> = {
  plomberie: { nom: 'Plomberie', icone: Bath },
  electricite: { nom: 'Électricité', icone: Lightbulb },
  mobilier: { nom: 'Mobilier', icone: BedDouble },
  climatisation: { nom: 'Clim / chauffage', icone: Snowflake },
  serrurerie: { nom: 'Serrure', icone: KeyRound },
  proprete: { nom: 'Propreté', icone: Sparkles },
  linge: { nom: 'Linge', icone: Shirt },
  autre: { nom: 'Autre', icone: Wrench },
}

export const GRAVITES: Record<GraviteIncident, { nom: string; aide: string; classe: string }> = {
  mineur: { nom: 'Mineur', aide: 'Peut attendre', classe: 'bg-refus-clair text-refus' },
  majeur: { nom: 'Majeur', aide: 'À traiter vite', classe: 'bg-en-cours-clair text-en-cours' },
  bloquant: { nom: 'Bloquant', aide: 'Chambre inutilisable', classe: 'bg-alerte-clair text-alerte' },
}

/** Lieux proposés pour un incident hors chambre. Tout autre lieu peut être écrit à la main. */
export const LIEUX = [
  'Couloir',
  'Escalier',
  'Ascenseur',
  'Réception',
  'Salle du petit-déjeuner',
  'Lingerie',
  'Parking',
  'Extérieur',
]

export const STATUTS_INCIDENT: Record<StatutIncident, string> = {
  ouvert: 'Ouvert',
  en_cours: 'Pris en charge',
  resolu: 'Résolu',
  ignore: 'Sans suite',
}

export const HORS_SERVICE = { nom: 'Hors service', icone: DoorClosed, plein: 'bg-encre text-white hachures' }

/** Phrase d'historique pour un événement du journal. */
export function raconter({ type, donnees }: Evenement): string {
  const texte = (cle: string) => String(donnees[cle] ?? '')
  switch (type) {
    case 'fiche.statut_change':
      return STATUTS[texte('nouveau') as StatutMenage]?.nom ?? texte('nouveau')
    case 'fiche.affectee':
      return donnees.nom ? `Affectée à ${texte('nom')}` : 'Affectation retirée'
    case 'fiche.modifiee':
      return Array.isArray(donnees.champs) && donnees.champs.join() === 'note' ? 'Note modifiée' : 'Programme modifié'
    case 'chambre.scannee':
      return 'Pastille scannée'
    case 'chambre.hors_service':
      return `Hors service${donnees.motif ? ` : ${texte('motif')}` : ''}`
    case 'chambre.en_service':
      return 'Remise en service'
    case 'incident.signale':
      return `Incident signalé : ${texte('titre')}`
    case 'incident.modifie':
      return `Incident « ${texte('titre')} » : ${STATUTS_INCIDENT[texte('statut') as StatutIncident] ?? ''}`
    case 'structure.modifiee':
      return 'Chambre modifiée'
    default:
      return type
  }
}

export function occupants({ adultes, enfants }: Fiche): string {
  const parties = []
  if (adultes) parties.push(`${adultes} adulte${adultes > 1 ? 's' : ''}`)
  if (enfants) parties.push(`${enfants} enfant${enfants > 1 ? 's' : ''}`)
  return parties.join(', ')
}

/** Ce que la personne doit savoir du passage, à côté de la catégorie : « Client parti · arrivée 14:00 ». */
export function passage(fiche: Fiche): string {
  const depart = fiche.depart_fait
    ? 'Client parti'
    : fiche.heure_depart
      ? `Départ prévu ${fiche.heure_depart}`
      : 'Départ non confirmé'
  const arrivee = fiche.arrivee_faite ? 'client arrivé' : fiche.heure_arrivee ? `arrivée ${fiche.heure_arrivee}` : ''
  switch (fiche.categorie) {
    case 'depart':
      return depart
    case 'arrivee':
      return fiche.arrivee_faite ? 'Client arrivé' : fiche.heure_arrivee ? `À ${fiche.heure_arrivee}` : ''
    case 'enchainement':
      return [depart, arrivee].filter(Boolean).join(' · ')
    default:
      return ''
  }
}
