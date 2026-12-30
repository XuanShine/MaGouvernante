/** Clé d'idempotence. `randomUUID` n'existe qu'en HTTPS ; un essai en HTTP sur le réseau local doit aussi fonctionner. */
export function nouvelleCle(): string {
  if (crypto.randomUUID) return crypto.randomUUID()
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (o) => o.toString(16).padStart(2, '0')).join('')
}
