/** Autant que le serveur en accepte en une fois. */
export const SERIE_MAX = 200

/**
 * Les numéros d'un couloir, du premier au dernier compris. Les zéros du premier sont gardés : « 001 » à « 012 ».
 * Vide si les deux bornes ne sont pas des numéros, dans le bon ordre.
 */
export function serie(depart: string, fin: string, pas = 1, sauf: readonly string[] = []): string[] {
  if (![depart, fin].every((n) => /^\d{1,9}$/.test(n))) return []
  const exclus = new Set(sauf.map(Number))
  const numeros: string[] = []
  // Un de trop suffit pour savoir que la série est trop longue.
  for (let n = Number(depart); n <= Number(fin) && numeros.length <= SERIE_MAX; n += pas)
    if (!exclus.has(n)) numeros.push(String(n).padStart(depart.length, '0'))
  return numeros
}

/** « 101, 102, 103 … 120 » */
export function resumer(noms: readonly string[]): string {
  return noms.length > 6 ? `${noms.slice(0, 3).join(', ')} … ${noms.at(-1)}` : noms.join(', ')
}
