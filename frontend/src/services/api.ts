import type {
  AuthMe,
  CategorieIncident,
  Chambre,
  ChambreDetail,
  Etage,
  FicheChambre,
  GraviteIncident,
  Hotel,
  Incident,
  MembreHotel,
  PhotoIncident,
  ProgrammeJour,
  RoleHotel,
  StatutIncident,
  StatutMenage,
  TagNfc,
  TagNfcResolve,
} from '../types/api'

const TOKEN_STORAGE_KEY = 'mg_bearer_token'

export class ApiError extends Error {
  status: number
  detail: string
  isNetworkError: boolean

  constructor(status: number, detail: string, isNetworkError = false) {
    super(detail)
    this.status = status
    this.detail = detail
    this.isNetworkError = isNetworkError
  }
}

export function setStoredBearerToken(token: string | null) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const bearer = localStorage.getItem(TOKEN_STORAGE_KEY)
  if (bearer && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${bearer}`)
  }
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let res: Response
  try {
    res = await fetch(path, {
      ...options,
      headers,
      credentials: 'include',
    })
  } catch {
    throw new ApiError(0, 'Serveur injoignable (mode hors-ligne)', true)
  }

  if (!res.ok) {
    let detail = `Erreur HTTP ${res.status}`
    try {
      const data = await res.json()
      if (typeof data?.detail === 'string') {
        detail = data.detail
      }
    } catch {
      // ignore non-JSON body
    }
    throw new ApiError(res.status, detail, false)
  }

  if (res.status === 204) {
    return undefined as T
  }
  return (await res.json()) as T
}

export const api = {
  // Auth
  login(identifiant: string, password: string, appareil = navigator.userAgent.slice(0, 100)) {
    return request<AuthMe>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ identifiant, password, appareil }),
    })
  },
  logout() {
    return request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' })
  },
  me() {
    return request<AuthMe>('/api/auth/me')
  },
  switchHotel(hotelId: number) {
    return request<AuthMe>('/api/auth/hotel', {
      method: 'POST',
      body: JSON.stringify({ hotel_id: hotelId }),
    })
  },

  // Hotels & Paramètres
  getHotelParametres() {
    return request<Hotel>('/api/hotel/parametres')
  },
  updateHotelParametres(data: Partial<Pick<Hotel, 'nom' | 'fuseau_horaire' | 'controle_gouvernante_obligatoire' | 'afficher_nom_client'>>) {
    return request<Hotel>('/api/hotel/parametres', {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  listSuperAdminHotels() {
    return request<Hotel[]>('/api/super-admin/hotels')
  },
  createSuperAdminHotel(data: {
    nom: string
    slug: string
    fuseau_horaire?: string
    controle_gouvernante_obligatoire?: boolean
    afficher_nom_client?: boolean
  }) {
    return request<Hotel>('/api/super-admin/hotels', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  updateSuperAdminHotel(hotelId: number, data: Partial<Hotel>) {
    return request<Hotel>(`/api/super-admin/hotels/${hotelId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  // Équipe
  listEquipe() {
    return request<MembreHotel[]>('/api/equipe')
  },
  createMembre(data: {
    identifiant: string
    nom: string
    email?: string | null
    password?: string
    role: RoleHotel
  }) {
    return request<MembreHotel>('/api/equipe', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  updateMembre(
    membreId: number,
    data: { nom?: string; email?: string | null; role?: RoleHotel; actif?: boolean; password?: string },
  ) {
    return request<MembreHotel>(`/api/equipe/${membreId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  revoquerSessionsMembre(membreId: number) {
    return request<{ revoquees: number }>(`/api/equipe/${membreId}/revoquer-sessions`, {
      method: 'POST',
    })
  },

  // Structure
  listEtages() {
    return request<Etage[]>('/api/etages')
  },
  createEtage(data: { numero: number; libelle: string; ordre: number }) {
    return request<Etage>('/api/etages', { method: 'POST', body: JSON.stringify(data) })
  },
  updateEtage(etageId: number, data: Partial<Pick<Etage, 'numero' | 'libelle' | 'ordre'>>) {
    return request<Etage>(`/api/etages/${etageId}`, { method: 'PATCH', body: JSON.stringify(data) })
  },
  deleteEtage(etageId: number) {
    return request<{ ok: boolean }>(`/api/etages/${etageId}`, { method: 'DELETE' })
  },
  listChambres(includeInactive = false) {
    return request<Chambre[]>(`/api/chambres?include_inactive=${includeInactive}`)
  },
  createChambre(data: Partial<Chambre> & { etage_id: number; nom: string }) {
    return request<Chambre>('/api/chambres', { method: 'POST', body: JSON.stringify(data) })
  },
  updateChambre(chambreId: number, data: Partial<Chambre>) {
    return request<Chambre>(`/api/chambres/${chambreId}`, { method: 'PATCH', body: JSON.stringify(data) })
  },
  archiveChambre(chambreId: number) {
    return request<{ ok: boolean }>(`/api/chambres/${chambreId}`, { method: 'DELETE' })
  },

  // NFC
  listTags(chambreId?: number) {
    const q = chambreId ? `?chambre_id=${chambreId}` : ''
    return request<TagNfc[]>(`/api/nfc/tags${q}`)
  },
  createTag(chambreId: number, data: { emplacement: string; uid_materiel?: string | null }) {
    return request<TagNfc>(`/api/nfc/chambres/${chambreId}/tags`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  updateTag(tagId: number, data: { emplacement?: string; uid_materiel?: string | null; actif?: boolean }) {
    return request<TagNfc>(`/api/nfc/tags/${tagId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  revokeTag(tagId: number) {
    return request<TagNfc>(`/api/nfc/tags/${tagId}`, { method: 'DELETE' })
  },
  resolveTag(token: string) {
    return request<TagNfcResolve>(`/api/nfc/resolve/${encodeURIComponent(token)}`)
  },

  // Ménage & Programme
  getProgramme(date?: string) {
    const q = date ? `?date=${encodeURIComponent(date)}` : ''
    return request<ProgrammeJour>(`/api/menage/programme${q}`)
  },
  updateFicheProgramme(chambreId: number, data: Record<string, unknown>, date?: string) {
    const q = date ? `?date=${encodeURIComponent(date)}` : ''
    return request<FicheChambre>(`/api/menage/fiches/${chambreId}${q}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    })
  },
  updateNoteMenage(chambreId: number, notesMenage: string, date?: string) {
    const q = date ? `?date=${encodeURIComponent(date)}` : ''
    return request<FicheChambre>(`/api/menage/fiches/${chambreId}/note${q}`, {
      method: 'PATCH',
      body: JSON.stringify({ notes_menage: notesMenage }),
    })
  },
  affecterEnMasse(data: {
    date_jour?: string
    assignee_user_id: number | null
    chambre_ids?: number[]
    etage_id?: number
  }) {
    return request<{ affectees: number }>('/api/menage/affectations', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  transitionStatut(
    chambreId: number,
    data: { nouveau_statut: StatutMenage; commentaire?: string; via_nfc?: boolean; tag_token?: string | null },
    date?: string,
  ) {
    const q = date ? `?date=${encodeURIComponent(date)}` : ''
    return request<FicheChambre>(`/api/menage/fiches/${chambreId}/transition${q}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  getChambreDetail(chambreId: number, date?: string) {
    const q = date ? `?date=${encodeURIComponent(date)}` : ''
    return request<ChambreDetail>(`/api/chambres/${chambreId}/detail${q}`)
  },

  // Incidents
  listIncidents(params?: { statut?: StatutIncident; gravite?: GraviteIncident; chambre_id?: number }) {
    const search = new URLSearchParams()
    if (params?.statut) search.set('statut', params.statut)
    if (params?.gravite) search.set('gravite', params.gravite)
    if (params?.chambre_id) search.set('chambre_id', String(params.chambre_id))
    const q = search.toString() ? `?${search.toString()}` : ''
    return request<Incident[]>(`/api/incidents${q}`)
  },
  createIncident(data: {
    chambre_id: number
    date_jour?: string
    categorie: CategorieIncident
    gravite: GraviteIncident
    titre: string
    description: string
    bloquer_chambre: boolean
  }) {
    return request<Incident>('/api/incidents', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  updateIncident(
    incidentId: number,
    data: {
      statut?: StatutIncident
      commentaire_resolution?: string
      debloquer_chambre?: boolean
    },
  ) {
    return request<Incident>(`/api/incidents/${incidentId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  uploadPhotoIncident(incidentId: number, file: File) {
    const form = new FormData()
    form.append('file', file)
    return request<PhotoIncident>(`/api/incidents/${incidentId}/photos`, {
      method: 'POST',
      body: form,
    })
  },
}
