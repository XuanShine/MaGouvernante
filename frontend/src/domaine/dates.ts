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
