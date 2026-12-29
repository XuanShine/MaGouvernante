import 'fake-indexeddb/auto'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ErreurApi, ErreurReseau } from '../src/api/client'
import type { CodeErreur } from '../src/api/types'
import { type Operation, ajouterOperation, listerOperations, retirerOperation } from '../src/hors-ligne/base'
import { type Envoi, envoyer, viderFile } from '../src/hors-ligne/file'
import { fiche, nouvelle, vers } from './donnees'

// Node refuse les adresses relatives, qu'un navigateur complète. Le client retient `Request` dès son import.
vi.hoisted(() => {
  globalThis.Request = class extends Request {
    constructor(adresse: RequestInfo | URL, init?: RequestInit) {
      super(typeof adresse === 'string' ? new URL(adresse, 'http://test.local') : adresse, init)
    }
  }
})

const refus = (status: number, code?: CodeErreur) => new ErreurApi(status, { code, detail: `refus ${status}` })
const ajouter = (chambre: number) => ajouterOperation(nouvelle(chambre, vers('en_cours', 'a_faire')))
const suivi = { surReussite: vi.fn(), surRefus: vi.fn() }

/** Envoi simulé : la chambre décide de la réponse. */
const envoiAvec = (erreurs: Record<number, Error>) =>
  vi.fn<Envoi>(async (o) => {
    const { chambre_id } = o
    if (chambre_id === null) return null
    if (erreurs[chambre_id]) throw erreurs[chambre_id]
    return fiche(chambre_id)
  })
const chambresEnvoyees = (envoi: ReturnType<typeof envoiAvec>) => envoi.mock.calls.map(([o]) => o.chambre_id)

beforeEach(async () => {
  vi.clearAllMocks()
  for (const u of [1, 2]) for (const o of await listerOperations(u)) await retirerOperation(o.numero)
})
afterEach(() => vi.unstubAllGlobals())

describe('viderFile', () => {
  it('envoie dans l’ordre et retire ce qui est accepté', async () => {
    for (const c of [103, 101, 102]) await ajouter(c)
    const envoi = envoiAvec({})
    expect(await viderFile(1, envoi, suivi)).toBe(false)
    expect(chambresEnvoyees(envoi)).toEqual([103, 101, 102])
    expect(suivi.surReussite).toHaveBeenCalledTimes(3)
    expect(await listerOperations(1)).toEqual([])
  })

  it.each([
    ['réseau coupé', new ErreurReseau()],
    ['session expirée', refus(401, 'non_authentifie')],
    ['trop de requêtes', refus(429)],
    ['même action déjà en cours', refus(409, 'requete_en_cours')],
  ])('%s : garde tout et s’arrête', async (_cas, erreur) => {
    await ajouter(101)
    await ajouter(102)
    const envoi = envoiAvec({ 101: erreur })
    expect(await viderFile(1, envoi, suivi)).toBe(true)
    expect(chambresEnvoyees(envoi)).toEqual([101])
    expect((await listerOperations(1)).map((o) => o.etat)).toEqual(['attente', 'attente'])
    expect(suivi.surRefus).not.toHaveBeenCalled()
  })

  it('panne sur une chambre : les autres chambres passent', async () => {
    for (const c of [101, 101, 102]) await ajouter(c)
    const envoi = envoiAvec({ 101: refus(500) })
    expect(await viderFile(1, envoi, suivi)).toBe(true)
    expect(chambresEnvoyees(envoi)).toEqual([101, 102])
    expect((await listerOperations(1)).map((o) => o.chambre_id)).toEqual([101, 101])
  })

  it('panne sur un incident hors chambre : rien d’autre n’attend', async () => {
    const incident = (titre: string) =>
      ajouterOperation(nouvelle(null, { nature: 'incident', corps: { titre }, photos: [], photos_envoyees: 0 }))
    await incident('Ascenseur')
    await incident('Couloir')
    await ajouter(101)
    const envoi = vi.fn<Envoi>(async (o) => {
      if (o.nature === 'incident' && o.corps.titre === 'Ascenseur') throw refus(500)
      return null
    })
    expect(await viderFile(1, envoi, suivi)).toBe(true)
    expect(envoi).toHaveBeenCalledTimes(3)
    expect(await listerOperations(1)).toMatchObject([{ corps: { titre: 'Ascenseur' }, etat: 'attente' }])
  })

  it('refus définitif : garde une trace, prévient, et ne renvoie plus', async () => {
    await ajouter(101)
    await ajouter(102)
    expect(await viderFile(1, envoiAvec({ 101: refus(409, 'statut_inattendu') }), suivi)).toBe(false)
    expect(suivi.surRefus).toHaveBeenCalledOnce()
    expect(await listerOperations(1)).toMatchObject([{ chambre_id: 101, etat: 'refusee', erreur: 'refus 409' }])

    const envoi = envoiAvec({})
    await viderFile(1, envoi, suivi)
    expect(envoi).not.toHaveBeenCalled()
  })

  it('n’envoie pas les actions d’une autre personne', async () => {
    await ajouterOperation(nouvelle(101, vers('en_cours', 'a_faire'), { utilisateur_id: 2 }))
    const envoi = envoiAvec({})
    await viderFile(1, envoi, suivi)
    expect(envoi).not.toHaveBeenCalled()
    expect(await listerOperations(2)).toHaveLength(1)
  })
})

describe('envoyer un incident avec photos', () => {
  it('reprend après une coupure sans recréer l’incident ni les photos déjà parties', async () => {
    await ajouterOperation(
      nouvelle(101, {
        nature: 'incident',
        corps: { titre: 'Fuite' },
        photos: [new Blob(['a']), new Blob(['b'])],
        photos_envoyees: 0,
      }),
    )
    const appels: string[] = []
    let coupure = true
    vi.stubGlobal('fetch', async (requete: Request) => {
      const cle = requete.headers.get('Idempotency-Key')!
      appels.push(`${new URL(requete.url).pathname} ${cle.split('-').slice(4).join('-') || 'incident'}`)
      if (cle.endsWith('-2') && coupure) throw new TypeError('réseau')
      return Response.json({ id: 7 }, { status: 201 })
    })

    expect(await viderFile(1, envoyer, suivi)).toBe(true)
    const [gardee] = (await listerOperations(1)) as Extract<Operation, { nature: 'incident' }>[]
    expect(gardee).toMatchObject({ incident_id: 7, photos_envoyees: 1 })

    coupure = false
    expect(await viderFile(1, envoyer, suivi)).toBe(false)
    expect(await listerOperations(1)).toEqual([])
    const [creation, photo] = ['/api/v1/hotels/1/incidents', '/api/v1/hotels/1/incidents/7/photos']
    expect(appels).toEqual([`${creation} incident`, `${photo} 1`, `${photo} 2`, `${photo} 2`])
  })
})
