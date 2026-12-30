import type { FicheMenage, StatutFiche } from '../api/types'

type Faits = {
  type: FicheMenage['type']
  ne_pas_deranger: boolean
  menages: Pick<FicheMenage['menages'][number], 'debut' | 'fin'>[]
  verifications: Pick<FicheMenage['verifications'][number], 'cree_le' | 'pret'>[]
}

/** La même règle que `statut_de` sur le serveur : `api/cas-statut.json` vérifie les deux. */
export function statutDe({ type, ne_pas_deranger, menages, verifications }: Faits): StatutFiche {
  if (menages.some((m) => m.fin === null)) return 'en_cours'
  const instant = (v: { cree_le: string }) => Date.parse(v.cree_le)
  const derniere = verifications.reduce<Faits['verifications'][number] | null>(
    (a, b) => (a && instant(a) >= instant(b) ? a : b),
    null,
  )
  if (derniere && menages.every((m) => Date.parse(m.debut) <= instant(derniere))) {
    return derniere.pret ? 'verifiee' : 'a_refaire'
  }
  if (menages.length) return 'faite'
  if (ne_pas_deranger) return 'ne_pas_deranger'
  return type === 'ne_pas_faire' ? 'rien_a_faire' : 'a_faire'
}

/** La réception peut-elle donner la chambre ? Nul quand la fiche n'en dit rien. */
export function estPrete(statut: StatutFiche): boolean | null {
  return statut === 'rien_a_faire' ? null : statut === 'faite' || statut === 'verifiee'
}
