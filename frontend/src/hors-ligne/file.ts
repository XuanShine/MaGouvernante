import { ErreurApi, api, messageDe, obtenir } from '../api/client'
import type { FicheMenage } from '../api/types'
import { type Operation, listerOperations, majOperation, retirerOperation } from './base'

/** Fait l'action sur le serveur. Renvoie la fiche à jour quand la réponse en contient une. */
export type Envoi = (operation: Operation) => Promise<FicheMenage | null>

const FICHE = '/hotels/{hotel_id}/programmes/{jour}/fiches/{chambre_id}'

export async function envoyer(operation: Operation): Promise<FicheMenage | null> {
  const { hotel_id, jour, effectue_le } = operation
  const header = { 'Idempotency-Key': operation.cle }

  if (operation.nature === 'signalement') {
    if (!operation.signalement_ids) {
      const [{ note, urgent }] = operation.signalements
      const { id } = await obtenir(
        api.POST('/hotels/{hotel_id}/signalements', {
          params: { path: { hotel_id }, header },
          body: { chambre_id: operation.chambre_id, note, urgent, effectue_le },
        }),
      )
      operation.signalement_ids = [id]
      await majOperation(operation)
    }
    await envoyerPhotos(operation, operation.signalement_ids)
    return null
  }

  const path = { hotel_id, jour, chambre_id: operation.chambre_id }
  const params = { path, header }
  switch (operation.nature) {
    case 'cocher':
      return obtenir(api.PATCH(FICHE, { params: { path }, body: operation.champs }))
    case 'commencer':
      return obtenir(api.POST(`${FICHE}/menages`, { params, body: { effectue_le } }))
    case 'finir':
      return obtenir(api.POST(`${FICHE}/menages/fin`, { params, body: { effectue_le } }))
    case 'annuler':
      return obtenir(api.DELETE(`${FICHE}/menages/en-cours`, { params }))
    case 'verification': {
      let fiche: FicheMenage | null = null
      if (!operation.signalement_ids) {
        const { pret, note } = operation
        const signalements = operation.signalements.map(({ note, urgent }) => ({ note, urgent }))
        const reponse = await obtenir(
          api.POST(`${FICHE}/verifications`, { params, body: { pret, note, signalements, effectue_le } }),
        )
        fiche = reponse.fiche
        operation.signalement_ids = reponse.verification.signalement_ids
        await majOperation(operation)
      }
      await envoyerPhotos(operation, operation.signalement_ids)
      return fiche
    }
  }
}

type AvecPhotos = Extract<Operation, { nature: 'signalement' | 'verification' }>

/** Une photo à la fois : après une coupure, seules les suivantes repartent. */
async function envoyerPhotos(operation: AvecPhotos, ids: number[]) {
  const photos = operation.signalements.flatMap((s, rang) => s.photos.map((blob) => ({ blob, signalement_id: ids[rang] })))
  while (operation.photos_envoyees < photos.length) {
    const rang = operation.photos_envoyees + 1
    const { blob, signalement_id } = photos[rang - 1]
    await obtenir(
      api.POST('/hotels/{hotel_id}/signalements/{signalement_id}/photos', {
        params: {
          path: { hotel_id: operation.hotel_id, signalement_id },
          header: { 'Idempotency-Key': `${operation.cle}-${rang}` },
        },
        body: { fichier: '' },
        bodySerializer: () => {
          const formulaire = new FormData()
          formulaire.append('fichier', blob, `photo-${rang}.jpg`)
          return formulaire
        },
      }),
    )
    operation.photos_envoyees = rang
    await majOperation(operation)
  }
}

/** Le serveur n'a pas dit non : la même demande peut aboutir plus tard. */
function reessayable(erreur: unknown): boolean {
  if (!(erreur instanceof ErreurApi)) return true
  return erreur.status >= 500 || [401, 408, 429].includes(erreur.status) || erreur.code === 'requete_en_cours'
}

interface Suivi {
  /** Attendu avant de retirer l'opération : l'écran a déjà la réponse du serveur, rien ne clignote. */
  surReussite: (operation: Operation, fiche: FicheMenage | null) => unknown
  surRefus: (operation: Operation) => void
}

/**
 * Envoie les opérations en attente, dans l'ordre où elles ont été faites.
 *
 * - Refus définitif : l'opération est gardée, marquée « refusée », pour que la personne la voie.
 * - Panne du serveur sur une chambre : la suite de cette chambre attend, le reste passe.
 * - Départ pointé : ce qui concerne cet hôtel attend la prochaine arrivée, le reste passe.
 * - Réseau coupé ou session expirée : tout attend.
 *
 * Renvoie `true` s'il reste des opérations à envoyer plus tard.
 */
export async function viderFile(utilisateurId: number, envoi: Envoi, suivi: Suivi): Promise<boolean> {
  const suspendues = new Set<number>()
  const hotelsFermes = new Set<number>()
  let reste = false
  for (const operation of await listerOperations(utilisateurId)) {
    const { chambre_id, hotel_id } = operation
    if (operation.etat !== 'attente' || hotelsFermes.has(hotel_id) || (chambre_id !== null && suspendues.has(chambre_id))) continue
    try {
      const fiche = await envoi(operation)
      await suivi.surReussite(operation, fiche)
      await retirerOperation(operation.numero)
    } catch (erreur) {
      if (erreur instanceof ErreurApi && erreur.code === 'pointage_requis') {
        reste = true
        hotelsFermes.add(hotel_id)
        continue
      }
      if (reessayable(erreur)) {
        if (!(erreur instanceof ErreurApi) || erreur.status < 500) return true
        reste = true
        // Hors chambre, les signalements ne dépendent pas les uns des autres : aucun n'en retient un autre.
        if (chambre_id !== null) suspendues.add(chambre_id)
        continue
      }
      operation.etat = 'refusee'
      operation.erreur = messageDe(erreur)
      await majOperation(operation)
      suivi.surRefus(operation)
    }
  }
  return reste
}
