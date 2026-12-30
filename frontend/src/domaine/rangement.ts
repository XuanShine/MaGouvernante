/** La liste où l'élément de rang `de` a pris le rang `vers`. */
export function deplacer<T>(liste: readonly T[], de: number, vers: number): T[] {
  const reste = liste.filter((_, rang) => rang !== de)
  return [...reste.slice(0, vers), liste[de], ...reste.slice(vers)]
}

/** Le rang qu'aurait chaque élément si celui de rang `de` prenait le rang `vers`. */
export function rangApres(rang: number, de: number, vers: number): number {
  if (rang === de) return vers
  if (de < rang && rang <= vers) return rang - 1
  if (vers <= rang && rang < de) return rang + 1
  return rang
}

/** Comme le serveur : les éléments cités dans l'ordre donné, puis les autres sans changement entre eux. */
export function ranger<T extends { id: number }>(liste: readonly T[], ids: readonly number[]): T[] {
  const place = (e: T) => (ids.includes(e.id) ? ids.indexOf(e.id) : ids.length)
  return [...liste].sort((a, b) => place(a) - place(b))
}
