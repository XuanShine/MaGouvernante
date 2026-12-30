import { shallowRef } from 'vue'

export interface Question {
  titre: string
  texte?: string
  oui: string
  danger?: boolean
  /** Affiche un champ de texte facultatif, avec ce libellé. */
  saisie?: string
}

export const question = shallowRef<(Question & { repondre: (reponse: string | null) => void }) | null>(null)

/** Renvoie le texte saisi (vide si rien), ou `null` si la personne renonce. */
export function demander(q: Question): Promise<string | null> {
  return new Promise((resoudre) => {
    question.value = {
      ...q,
      repondre(reponse) {
        question.value = null
        resoudre(reponse)
      },
    }
  })
}
