export type RoleHotel = 'admin' | 'gouvernante' | 'femme_de_menage' | 'maintenance'

export type CategorieMenage = 'enchainement' | 'arrivee' | 'depart' | 'recouche' | 'bloquee' | 'libre'

export type StatutMenage =
  | 'a_faire'
  | 'en_cours'
  | 'a_controler'
  | 'prete'
  | 'ne_pas_deranger'
  | 'refus_recouche'
  | 'hors_service'

export type OrigineDonnee = 'manuel' | 'pms'

export type TypeAction =
  | 'scan_nfc'
  | 'changement_statut'
  | 'affectation'
  | 'reprise_demandee'
  | 'incident_cree'
  | 'incident_resolu'
  | 'forcage_pms'

export type CategorieIncident =
  | 'plomberie'
  | 'electricite'
  | 'mobilier'
  | 'climatisation'
  | 'serrurerie'
  | 'proprete'
  | 'linge'
  | 'autre'

export type GraviteIncident = 'mineur' | 'majeur' | 'bloquant'
export type StatutIncident = 'ouvert' | 'en_cours' | 'resolu' | 'ignore'

export interface HotelDisponible {
  id: number
  nom: string
  slug: string
  role: RoleHotel
}

export interface Hotel {
  id: number
  nom: string
  slug: string
  fuseau_horaire: string
  controle_gouvernante_obligatoire: boolean
  afficher_nom_client: boolean
  pilotage_pms_actif: boolean
  pms_source: string | null
  actif: boolean
  cree_le: string
}

export interface UserMe {
  id: number
  identifiant: string
  email: string | null
  nom: string
  langue: string
  est_super_admin: boolean
}

export interface AuthMe {
  user: UserMe
  hotel: Hotel | null
  role: RoleHotel | null
  hotels_disponibles: HotelDisponible[]
  session_id: number
  token?: string | null
}

export interface MembreHotel {
  membre_id: number
  user_id: number
  identifiant: string
  email: string | null
  nom: string
  role: RoleHotel
  actif: boolean
  user_actif: boolean
  langue: string
}

export interface Etage {
  id: number
  hotel_id: number
  numero: number
  libelle: string
  ordre: number
}

export interface Chambre {
  id: number
  hotel_id: number
  etage_id: number
  external_id: string | null
  nom: string
  position: number
  type_chambre: string | null
  configuration_lits: string | null
  capacite_personnes: number | null
  equipements: string[]
  notes_permanentes: string
  duree_estimee_recouche_min: number | null
  duree_estimee_depart_min: number | null
  statut_courant: StatutMenage
  hors_service: boolean
  statut_modifie_le: string
  active: boolean
}

export interface TagNfc {
  id: number
  hotel_id: number
  chambre_id: number
  chambre_nom: string | null
  token: string
  url_ndef: string
  uid_materiel: string | null
  emplacement: string
  actif: boolean
  cree_le: string
  dernier_scan_le: string | null
}

export interface TagNfcResolve {
  tag_id: number
  chambre_id: number
  chambre_nom: string
  etage_id: number
  statut_courant: StatutMenage
  token: string
}

export interface Etiquette {
  nom: string
  couleur: string
}

export interface ActionPrincipale {
  cible: StatutMenage
  libelle: string
  variante: 'primary' | 'success' | 'warning' | 'secondary'
}

export interface FicheChambre {
  fiche_id: number
  chambre_id: number
  etage_id: number
  chambre_nom: string
  position: number
  type_chambre: string | null
  configuration_lits: string | null
  capacite_personnes: number | null
  hors_service: boolean
  date_jour: string
  source_programme: OrigineDonnee
  categorie: CategorieMenage
  depart_fait: boolean
  arrivee_faite: boolean
  heure_check_out: string | null
  heure_check_in: string | null
  adultes: number | null
  enfants: number | null
  nom_client: string | null
  etiquettes: Etiquette[]
  consignes_reception: string
  bloquee_pms: boolean
  prioritaire: boolean
  statut_menage: StatutMenage
  assignee_user_id: number | null
  assignee_nom: string | null
  notes_menage: string
  debut_menage_le: string | null
  fin_menage_le: string | null
  valide_le: string | null
  dernier_scan_nfc_le: string | null
  incidents_ouverts_count: number
  action_principale: ActionPrincipale | null
  transitions_autorisees: StatutMenage[]
}

export interface EtageProgramme {
  etage_id: number
  numero: number
  libelle: string
  ordre: number
  chambres: FicheChambre[]
  nb_pretes: number
  nb_total: number
}

export interface ProgrammeResume {
  total: number
  a_faire: number
  en_cours: number
  a_controler: number
  pretes: number
  ne_pas_deranger: number
  refus_recouche: number
  hors_service: number
  incidents_ouverts: number
}

export interface AssigneeOption {
  user_id: number
  nom: string
  role: RoleHotel
}

export interface NfcIndexItem {
  token: string
  chambre_id: number
}

export interface ProgrammeJour {
  date_jour: string
  hotel_id: number
  pilotage_pms_actif: boolean
  controle_gouvernante_obligatoire: boolean
  etages: EtageProgramme[]
  resume: ProgrammeResume
  assignees: AssigneeOption[]
  nfc_index: NfcIndexItem[]
}

export interface PhotoIncident {
  id: number
  url: string
  taille_octets: number
  cree_le: string
}

export interface Incident {
  id: number
  hotel_id: number
  chambre_id: number
  chambre_nom: string
  fiche_jour_id: number | null
  signale_par_user_id: number | null
  signale_par_nom: string | null
  categorie: CategorieIncident
  gravite: GraviteIncident
  statut: StatutIncident
  titre: string
  description: string
  bloquer_chambre: boolean
  resolu_par_user_id: number | null
  resolu_par_nom: string | null
  commentaire_resolution: string
  cree_le: string
  resolu_le: string | null
  photos: PhotoIncident[]
}

export interface HistoriqueAction {
  id: number
  type_action: TypeAction
  user_id: number | null
  user_nom: string | null
  ancien_statut: string | null
  nouveau_statut: string | null
  via_nfc: boolean
  commentaire: string
  cree_le: string
}

export interface ChambreDetail {
  chambre: Chambre
  etage: Etage
  fiche: FicheChambre
  incidents_ouverts: Incident[]
  tags_nfc: TagNfc[]
  historique: HistoriqueAction[]
}
