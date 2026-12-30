import 'fake-indexeddb/auto'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ErreurApi, ErreurReseau } from '../src/api/client'
import type { CodeErreur } from '../src/api/types'
import { type Operation, ajouterOperation, listerOperations, retirerOperation } from '../src/hors-ligne/base'
import { type Envoi, envoyer, viderFile } from '../src/hors-ligne/file'
import { brouillon, fiche, nouvelle, signaler, verifier } from './donnees'

// Node refuse les adresses relatives, qu'un navigateur complète. Le client retient `Request` dès son import.
vi.hoisted(() => {
  globalThis.Request = class extends Request {
    constructor(adresse: RequestInfo | URL, init?: RequestInit) {
      super(typeof adresse === 'string' ? new URL(adresse, 'http://test.local') : adresse, init)
    }
  }
})

const refus = (status: number, code?: CodeErreur) => new ErreurApi(status, { code, detail: `refus ${status}` })
const ajouter = (chambre: number) => ajouterOperation(nouvelle(chambre, { nature: 'commencer' }))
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

  it('départ pointé : garde les actions de cet hôtel, envoie celles des autres', async () => {
    await ajouter(101)
    await ajouter(102)
    await ajouterOperation({ ...nouvelle(501, { nature: 'commencer' }), hotel_id: 2 })
    const envoi = envoiAvec({ 101: refus(403, 'pointage_requis') })
    expect(await viderFile(1, envoi, suivi)).toBe(true)
    expect(chambresEnvoyees(envoi)).toEqual([101, 501])
    expect((await listerOperations(1)).map((o) => [o.chambre_id, o.etat])).toEqual([
      [101, 'attente'],
      [102, 'attente'],
    ])
    expect(suivi.surRefus).not.toHaveBeenCalled()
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

  it('panne sur un signalement hors chambre : rien d’autre n’attend', async () => {
    await ajouterOperation(nouvelle(null, signaler(brouillon('Ascenseur'))))
    await ajouterOperation(nouvelle(null, signaler(brouillon('Couloir'))))
    await ajouter(101)
    const envoi = vi.fn<Envoi>(async (o) => {
      if (o.nature === 'signalement' && o.signalements[0].note === 'Ascenseur') throw refus(500)
      return null
    })
    expect(await viderFile(1, envoi, suivi)).toBe(true)
    expect(envoi).toHaveBeenCalledTimes(3)
    expect(await listerOperations(1)).toMatchObject([{ signalements: [{ note: 'Ascenseur' }], etat: 'attente' }])
  })

  it('ne retire une action qu’une fois sa réponse prise en compte par l’écran', async () => {
    await ajouter(101)
    let restantes = -1
    await viderFile(1, envoiAvec({}), {
      ...suivi,
      surReussite: async () => {
        await Promise.resolve()
        restantes = (await listerOperations(1)).length
      },
    })
    expect(restantes).toBe(1)
    expect(await listerOperations(1)).toEqual([])
  })

  it('refus définitif : garde une trace, prévient, et ne renvoie plus', async () => {
    await ajouter(101)
    await ajouter(102)
    expect(await viderFile(1, envoiAvec({ 101: refus(409, 'aucun_menage') }), suivi)).toBe(false)
    expect(suivi.surRefus).toHaveBeenCalledOnce()
    expect(await listerOperations(1)).toMatchObject([{ chambre_id: 101, etat: 'refusee', erreur: 'refus 409' }])

    const envoi = envoiAvec({})
    await viderFile(1, envoi, suivi)
    expect(envoi).not.toHaveBeenCalled()
  })

  it('n’envoie pas les actions d’une autre personne', async () => {
    await ajouterOperation(nouvelle(101, { nature: 'commencer' }, { utilisateur_id: 2 }))
    const envoi = envoiAvec({})
    await viderFile(1, envoi, suivi)
    expect(envoi).not.toHaveBeenCalled()
    expect(await listerOperations(2)).toHaveLength(1)
  })
})

describe('envoyer', () => {
  /** Note chaque appel, et coupe le réseau à la demande. */
  function serveur(reponse: (chemin: string) => unknown) {
    const etat = { appels: [] as string[], coupure: '' }
    vi.stubGlobal('fetch', async (requete: Request) => {
      const chemin = new URL(requete.url).pathname.replace('/api/v1/hotels/1/', '')
      const rang = requete.headers.get('Idempotency-Key')?.split('-').slice(4).join('-')
      const appel = [requete.method, chemin, rang].filter(Boolean).join(' ')
      etat.appels.push(appel)
      if (appel === etat.coupure) throw new TypeError('réseau')
      return Response.json(reponse(chemin), { status: 201 })
    })
    return etat
  }

  it('une vérification : chaque photo va au bon signalement, et rien ne repart deux fois après une coupure', async () => {
    const photos = (...noms: string[]) => noms.map((n) => new Blob([n]))
    const signalements = [brouillon('Fuite', { photos: photos('a', 'b') }), brouillon('Ampoule'), brouillon('Rideau', { photos: photos('c') })]
    await ajouterOperation(nouvelle(101, verifier(false, 'À revoir', signalements)))
    const recue = fiche(101, { statut: 'a_refaire' })
    const s = serveur((chemin) => (chemin.endsWith('verifications') ? { verification: { signalement_ids: [7, 8, 9] }, fiche: recue } : { id: 1 }))
    s.coupure = 'POST signalements/7/photos 2'

    expect(await viderFile(1, envoyer, suivi)).toBe(true)
    const [gardee] = (await listerOperations(1)) as Extract<Operation, { nature: 'verification' }>[]
    expect(gardee).toMatchObject({ signalement_ids: [7, 8, 9], photos_envoyees: 1 })
    expect(suivi.surReussite).not.toHaveBeenCalled()

    s.coupure = ''
    expect(await viderFile(1, envoyer, suivi)).toBe(false)
    expect(await listerOperations(1)).toEqual([])
    expect(s.appels).toEqual([
      'POST programmes/2026-03-10/fiches/101/verifications',
      'POST signalements/7/photos 1',
      'POST signalements/7/photos 2',
      'POST signalements/7/photos 2',
      'POST signalements/9/photos 3',
    ])
  })

  it('un signalement hors chambre ne passe par aucune fiche', async () => {
    await ajouterOperation(nouvelle(null, signaler(brouillon('Ascenseur', { photos: [new Blob(['a'])] }))))
    const s = serveur(() => ({ id: 4 }))
    expect(await viderFile(1, envoyer, suivi)).toBe(false)
    expect(s.appels).toEqual(['POST signalements', 'POST signalements/4/photos 1'])
  })

  it('un ménage rend la fiche à jour', async () => {
    await ajouterOperation(nouvelle(101, { nature: 'commencer' }))
    await ajouterOperation(nouvelle(101, { nature: 'finir' }))
    await ajouterOperation(nouvelle(101, { nature: 'annuler' }))
    await ajouterOperation(nouvelle(101, { nature: 'cocher', champs: { parti: true } }))
    const s = serveur(() => fiche(101, { note: 'du serveur' }))
    expect(await viderFile(1, envoyer, suivi)).toBe(false)
    const base = 'programmes/2026-03-10/fiches/101'
    expect(s.appels).toEqual([`POST ${base}/menages`, `POST ${base}/menages/fin`, `DELETE ${base}/menages/en-cours`, `PATCH ${base}`])
    expect(suivi.surReussite).toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ note: 'du serveur' }))
  })
})
