import type {
  CategorieIncident,
  CategorieMenage,
  GraviteIncident,
  RoleHotel,
  StatutIncident,
  StatutMenage,
  TypeAction,
} from '../types/api'

export const STATUT_LABELS: Record<StatutMenage, string> = {
  a_faire: 'À faire',
  en_cours: 'En cours',
  a_controler: 'À contrôler',
  prete: 'Prête',
  ne_pas_deranger: 'Ne pas déranger',
  refus_recouche: 'Refus recouche',
  hors_service: 'Hors service',
}

export const STATUT_BADGES: Record<StatutMenage, string> = {
  a_faire: 'bg-amber-100 text-amber-800 border-amber-200',
  en_cours: 'bg-sky-100 text-sky-800 border-sky-200',
  a_controler: 'bg-violet-100 text-violet-800 border-violet-200',
  prete: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  ne_pas_deranger: 'bg-orange-100 text-orange-800 border-orange-200',
  refus_recouche: 'bg-slate-200 text-slate-700 border-slate-300',
  hors_service: 'bg-rose-100 text-rose-800 border-rose-200',
}

export const CATEGORIE_MENAGE_LABELS: Record<CategorieMenage, string> = {
  enchainement: 'Enchaînement',
  arrivee: 'Arrivée',
  depart: 'Départ',
  recouche: 'Recouche',
  bloquee: 'Bloquée',
  libre: 'Libre',
}

export const CATEGORIE_MENAGE_BADGES: Record<CategorieMenage, string> = {
  enchainement: 'bg-rose-50 text-rose-700 border-rose-200',
  depart: 'bg-sky-50 text-sky-700 border-sky-200',
  arrivee: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  recouche: 'bg-teal-50 text-teal-700 border-teal-200',
  bloquee: 'bg-red-100 text-red-800 border-red-200',
  libre: 'bg-slate-100 text-slate-600 border-slate-200',
}

export const ROLE_LABELS: Record<RoleHotel, string> = {
  admin: 'Administrateur',
  gouvernante: 'Gouvernante',
  femme_de_menage: 'Femme de ménage',
  maintenance: 'Maintenance',
}

export const CATEGORIE_INCIDENT_LABELS: Record<CategorieIncident, string> = {
  plomberie: 'Plomberie',
  electricite: 'Électricité',
  mobilier: 'Mobilier',
  climatisation: 'Climatisation',
  serrurerie: 'Serrurerie',
  proprete: 'Propreté',
  linge: 'Linge',
  autre: 'Autre',
}

export const GRAVITE_LABELS: Record<GraviteIncident, string> = {
  mineur: 'Mineur',
  majeur: 'Majeur',
  bloquant: 'Bloquant',
}

export const GRAVITE_BADGES: Record<GraviteIncident, string> = {
  mineur: 'bg-slate-100 text-slate-700 border-slate-200',
  majeur: 'bg-amber-100 text-amber-800 border-amber-200',
  bloquant: 'bg-rose-100 text-rose-800 border-rose-200',
}

export const STATUT_INCIDENT_LABELS: Record<StatutIncident, string> = {
  ouvert: 'Ouvert',
  en_cours: 'En cours',
  resolu: 'Résolu',
  ignore: 'Ignoré',
}

export const TYPE_ACTION_LABELS: Record<TypeAction, string> = {
  scan_nfc: 'Scan NFC',
  changement_statut: 'Statut modifié',
  affectation: 'Affectation',
  reprise_demandee: 'Reprise demandée',
  incident_cree: 'Incident signalé',
  incident_resolu: 'Incident résolu',
  forcage_pms: 'Forçage PMS',
}

export function formatHeure(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}

export function formatDateHeure(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleString('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function todayLocalIso(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}
