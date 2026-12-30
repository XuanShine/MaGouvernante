/** Un « jour » est toujours une date `AAAA-MM-JJ` dans le fuseau de l'hôtel, jamais celui du téléphone. */

export function jourDans(fuseau: string, instant: number | Date = Date.now()): string {
  // La Suède écrit ses dates au format ISO.
  return new Intl.DateTimeFormat('sv-SE', { timeZone: fuseau }).format(instant)
}

export function decaler(jour: string, nombre: number): string {
  const date = new Date(`${jour}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + nombre)
  return date.toISOString().slice(0, 10)
}

/** Avant l'heure de planification de l'hôtel (`HH:MM`), on prépare le jour même ; à partir d'elle, le lendemain. */
export function jourAPreparer(fuseau: string, planification: string, instant: number | Date = Date.now()): string {
  const heure = new Intl.DateTimeFormat('sv-SE', { hour: '2-digit', minute: '2-digit', timeZone: fuseau }).format(instant)
  const aujourdhui = jourDans(fuseau, instant)
  return heure < planification ? aujourdhui : decaler(aujourdhui, 1)
}

export function estUnJour(texte: unknown): texte is string {
  // Pendant la frappe de « 2026 », un champ de date passe par l'an 2, 20 puis 202.
  if (typeof texte !== 'string' || !/^2\d{3}-\d{2}-\d{2}$/.test(texte)) return false
  // Un navigateur lit le « 31 février » comme le 3 mars.
  return !Number.isNaN(Date.parse(texte)) && decaler(texte, 0) === texte
}

export function jourLisible(jour: string, aujourdhui: string): string {
  if (jour === aujourdhui) return "Aujourd'hui"
  if (jour === decaler(aujourdhui, 1)) return 'Demain'
  if (jour === decaler(aujourdhui, -1)) return 'Hier'
  return dateLongue(jour)
}

export function dateLongue(jour: string): string {
  return new Intl.DateTimeFormat('fr-FR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    timeZone: 'UTC',
  }).format(new Date(`${jour}T00:00:00Z`))
}

export function heure(instant: string, fuseau: string): string {
  return new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit', timeZone: fuseau }).format(
    new Date(instant),
  )
}

/** « 14:05 » le jour même, « 21 déc. 14:05 » sinon. */
export function moment(instant: string, fuseau: string, maintenant: number | Date = Date.now()): string {
  const date = new Date(instant)
  if (jourDans(fuseau, date) === jourDans(fuseau, maintenant)) return heure(instant, fuseau)
  return new Intl.DateTimeFormat('fr-FR', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: fuseau,
  }).format(date)
}

export function duree(minutes: number): string {
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  return h ? `${h} h${m ? ` ${String(m).padStart(2, '0')}` : ''}` : `${m} min`
}
