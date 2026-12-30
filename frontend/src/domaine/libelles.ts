import { Check, CheckCheck, CircleDashed, CircleSlash, Minus, Moon, RotateCcw, Sparkles } from 'lucide-vue-next'
import type { Component } from 'vue'
import type { FicheMenage, LigneHistorique, RoleMembre, StatutFiche, TypeMenage } from '../api/types'
import { jourDans, jourLisible } from './dates'
import { enumerer } from './repartition'

interface Apparence {
  nom: string
  icone: Component
  /** Couleurs de l'étiquette de porte. */
  plein: string
}

/** Vert : la réception peut donner la chambre. Vert plein : la gouvernante l'a vérifiée. */
export const STATUTS: Record<StatutFiche, Apparence> = {
  a_faire: { nom: 'À faire', icone: CircleDashed, plein: 'bg-white text-marine' },
  en_cours: { nom: 'En cours', icone: Sparkles, plein: 'bg-en-cours text-white' },
  a_refaire: { nom: 'À refaire', icone: RotateCcw, plein: 'bg-alerte text-white' },
  faite: { nom: 'Faite', icone: Check, plein: 'bg-prete-clair text-prete' },
  verifiee: { nom: 'Vérifiée', icone: CheckCheck, plein: 'bg-prete text-white' },
  ne_pas_deranger: { nom: 'Ne pas déranger', icone: Moon, plein: 'bg-ne-pas-deranger text-white' },
  rien_a_faire: { nom: 'Rien à faire', icone: CircleSlash, plein: 'bg-neutre text-white' },
}

export const SANS_FICHE: Apparence = { nom: 'Rien de prévu', icone: Minus, plein: 'bg-neutre-clair text-discret' }

export const apparenceDe = (fiche: FicheMenage | null): Apparence => (fiche ? STATUTS[fiche.statut] : SANS_FICHE)

export const TYPES: Record<TypeMenage, { nom: string; court?: string; aide?: string }> = {
  depart: { nom: 'Départ' },
  recouche: { nom: 'Recouche' },
  recouche_plus: { nom: 'Recouche+', aide: 'avec changement des draps' },
  changement_chambre: { nom: 'Changement de chambre', court: 'Changement', aide: 'détails dans la note' },
  ne_pas_faire: { nom: 'Ne pas faire' },
  autre: { nom: 'Autre', aide: 'à préciser dans la note' },
}

export const ROLES: Record<RoleMembre, string> = {
  admin: 'Direction',
  gouvernante: 'Gouvernante',
  receptionniste: 'Réception',
  femme_de_menage: 'Ménage',
  maintenance: 'Maintenance',
}
/** Ceux qu'une personne peut avoir, les plus nombreux d'abord. */
export const ROLES_MEMBRE: RoleMembre[] = ['femme_de_menage', 'gouvernante', 'receptionniste', 'maintenance', 'admin']

/** Ce que la direction règle pour chaque rôle, et le champ de l'hôtel où c'est gardé. */
export const REGLAGES_ROLES = [
  { champ: 'roles_pointage', nom: 'Pointage', aide: "Accès à l'application seulement entre l'arrivée et le départ" },
  { champ: 'roles_preparation', nom: 'Préparer la liste des chambres', aide: 'Départs, recouches, horaires et notes de chaque jour' },
  { champ: 'roles_affectation', nom: 'Affecter les chambres', aide: 'Choisir qui fait quelles chambres' },
  { champ: 'roles_chambres', nom: 'Modifier les chambres', aide: 'Réglages > Chambres et étages' },
] as const

/** Ce que la personne doit savoir du passage : « Client parti · arrivée 14:00 ». */
export function passage(fiche: FicheMenage): string {
  const depart = fiche.parti
    ? 'Client parti'
    : fiche.heure_depart
      ? `Départ prévu ${fiche.heure_depart}`
      : fiche.type === 'depart'
        ? 'Départ non confirmé'
        : ''
  const arrivee = fiche.heure_arrivee ? `${depart ? 'arrivée' : 'Arrivée'} ${fiche.heure_arrivee}` : ''
  return [depart, arrivee].filter(Boolean).join(' · ')
}

function raconterChamp(champ: string, valeur: unknown): string {
  switch (champ) {
    case 'type':
      return TYPES[valeur as TypeMenage]?.nom ?? String(valeur)
    case 'heure_depart':
      return valeur ? `départ ${valeur}` : 'heure de départ effacée'
    case 'heure_arrivee':
      return valeur ? `arrivée ${valeur}` : "heure d'arrivée effacée"
    case 'parti':
      return valeur ? 'client parti' : 'client pas encore parti'
    case 'ne_pas_deranger':
      return valeur ? 'ne pas déranger' : 'peut être dérangé'
    default:
      return champ
  }
}

/** Phrase d'historique. Le texte d'une note de fiche n'y figure jamais, il est sur la fiche. */
export function raconter({ action, details, cree_le }: LigneHistorique, fuseau: string): string {
  const texte = (cle: string) => String(details[cle] ?? '')
  const jour = texte('jour')
  const fait = jourDans(fuseau, new Date(cree_le))
  const pour = jour && jour !== fait ? ` pour ${jourLisible(jour, fait).toLowerCase()}` : ''

  switch (action) {
    case 'hotel.modifie':
      return "Réglages de l'hôtel modifiés"
    case 'structure.modifiee':
      return 'Chambre modifiée'
    case 'fiche.creee':
    case 'fiche.modifiee': {
      const champs = Object.entries((details.champs ?? {}) as Record<string, unknown>)
      const phrase = champs.map(([champ, valeur]) => raconterChamp(champ, valeur)).join(', ')
      return `${action === 'fiche.creee' ? 'Fiche créée' : 'Fiche modifiée'}${pour} : ${phrase}`
    }
    case 'fiche.affectee':
      return `Confiée à ${enumerer(details.noms as string[]) || 'personne'}${pour}`
    case 'fiche.supprimee':
      return `Fiche supprimée${pour}`
    case 'menage.commence':
      return 'Ménage commencé'
    case 'menage.fini':
      return details.personne ? `Ménage de ${texte('personne')} terminé` : 'Ménage terminé'
    case 'menage.annule':
      return 'Ménage annulé, commencé par erreur'
    case 'verification.faite':
      return `${details.pret ? 'Vérifiée, prête' : 'À refaire'}${details.note ? ` : ${texte('note')}` : ''}`
    case 'signalement.cree':
      return `Signalement${details.urgent ? ' urgent' : ''} : ${texte('note')}`
    case 'signalement.modifie':
      return `${details.photo ? 'Photo ajoutée' : 'Signalement modifié'} : ${texte('note')}`
    case 'signalement.note':
      return `Note ajoutée à « ${texte('note')} » : ${texte('ajout')}`
    case 'signalement.resolu':
      return `Signalement réglé : ${texte('note')}`
    case 'signalement.rouvert':
      return `Signalement rouvert : ${texte('note')}`
  }
}
