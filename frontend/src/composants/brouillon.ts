import type { Brouillon } from '../hors-ligne/base'

/** Un signalement en cours de saisie, avec l'aperçu de ses photos. */
export interface Saisi {
  note: string
  urgent: boolean
  photos: { blob: Blob; apercu: string }[]
}

export const nouveauSaisi = (): Saisi => ({ note: '', urgent: false, photos: [] })

export const pourEnvoi = ({ note, urgent, photos }: Saisi): Brouillon => ({
  note: note.trim(),
  urgent,
  photos: photos.map((p) => p.blob),
})

/** Les aperçus occupent la mémoire tant qu'on ne les rend pas. */
export const liberer = (saisi: Saisi) => saisi.photos.forEach((p) => URL.revokeObjectURL(p.apercu))
