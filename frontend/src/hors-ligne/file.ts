import { ErreurApi, api, messageDe, obtenir } from '../api/client'
import type { Fiche } from '../api/types'
import { type Operation, listerOperations, majOperation, retirerOperation } from './base'

/** Fait l'action sur le serveur. Renvoie la fiche à jour quand la réponse en contient une. */
export type Envoi = (operation: Operation) => Promise<Fiche | null>

export async function envoyer(operation: Operation): Promise<Fiche | null> {
  const { hotel_id, jour, effectue_le } = operation
  const header = { 'Idempotency-Key': operation.cle }

  switch (operation.nature) {
    case 'transition':
      return obtenir(
        api.POST('/hotels/{hotel_id}/programmes/{jour}/fiches/{chambre_id}/transitions', {
          params: { path: { hotel_id, jour, chambre_id: operation.chambre_id }, header },
          body: {
            vers: operation.vers,
            depuis: operation.depuis,
            commentaire: operation.commentaire,
            jeton_pastille: operation.jeton_pastille,
            effectue_le,
          },
        }),
      )
    case 'note':
      return obtenir(
        api.PATCH('/hotels/{hotel_id}/programmes/{jour}/fiches/{chambre_id}', {
          params: { path: { hotel_id, jour, chambre_id: operation.chambre_id } },
          body: { note: operation.note },
        }),
      )
    case 'scan':
      await obtenir(api.POST('/scans', { params: { header }, body: { jeton: operation.jeton, effectue_le } }))
      return null
    case 'incident': {
      if (operation.incident_id === undefined) {
        const incident = await obtenir(
          api.POST('/hotels/{hotel_id}/incidents', {
            params: { path: { hotel_id }, header },
            body: { ...operation.corps, chambre_id: operation.chambre_id, effectue_le },
          }),
        )
        operation.incident_id = incident.id
        await majOperation(operation)
      }
      while (operation.photos_envoyees < operation.photos.length) {
        const rang = operation.photos_envoyees + 1
        const photo = operation.photos[rang - 1]
        await obtenir(
          api.POST('/hotels/{hotel_id}/incidents/{incident_id}/photos', {
            params: {
              path: { hotel_id, incident_id: operation.incident_id },
              header: { 'Idempotency-Key': `${operation.cle}-${rang}` },
            },
            body: { fichier: '' },
            bodySerializer: () => {
              const formulaire = new FormData()
              formulaire.append('fichier', photo, `photo-${rang}.jpg`)
              return formulaire
            },
          }),
        )
        operation.photos_envoyees = rang
        await majOperation(operation)
      }
      return null
    }
  }
}

/** Le serveur n'a pas dit non : la même demande peut aboutir plus tard. */
function reessayable(erreur: unknown): boolean {
  if (!(erreur instanceof ErreurApi)) return true
  return erreur.status >= 500 || [401, 408, 429].includes(erreur.status) || erreur.code === 'requete_en_cours'
}

interface Suivi {
  surReussite: (operation: Operation, fiche: Fiche | null) => void
  surRefus: (operation: Operation) => void
}

/**
 * Envoie les opérations en attente, dans l'ordre où elles ont été faites.
 *
 * - Refus définitif : l'opération est gardée, marquée « refusée », pour que la personne la voie.
 * - Panne du serveur sur une chambre : la suite de cette chambre attend, le reste passe.
 * - Réseau coupé ou session expirée : tout attend.
 *
 * Renvoie `true` s'il reste des opérations à envoyer plus tard.
 */
export async function viderFile(utilisateurId: number, envoi: Envoi, suivi: Suivi): Promise<boolean> {
  const suspendues = new Set<number>()
  let reste = false
  for (const operation of await listerOperations(utilisateurId)) {
    const { chambre_id } = operation
    if (operation.etat !== 'attente' || (chambre_id !== null && suspendues.has(chambre_id))) continue
    try {
      const fiche = await envoi(operation)
      suivi.surReussite(operation, fiche)
      await retirerOperation(operation.numero)
    } catch (erreur) {
      if (reessayable(erreur)) {
        if (!(erreur instanceof ErreurApi) || erreur.status < 500) return true
        reste = true
        // Hors chambre, les incidents ne dépendent pas les uns des autres : aucun n'en retient un autre.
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
