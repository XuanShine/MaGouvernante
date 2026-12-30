import 'fake-indexeddb/auto'
import { IDBFactory, IDBOpenDBRequest } from 'fake-indexeddb'
import { openDB } from 'idb'
import { expect, it, vi } from 'vitest'
import { lireCache, listerOperations } from '../src/hors-ligne/base'
import { nouvelle } from './donnees'

it('après une mise à jour, garde les actions en attente mais relit les programmes', async () => {
  const ancienne = await openDB('mg-terrain', 2, {
    upgrade(db) {
      db.createObjectStore('operations', { keyPath: 'numero', autoIncrement: true })
      db.createObjectStore('cache')
    },
    // Comme un onglet resté ouvert, qui laisse la place.
    blocking: () => ancienne.close(),
  })
  await ancienne.add('operations', nouvelle(101, { nature: 'commencer' }))
  await ancienne.put('cache', { fiches: [{ affecte_a: null }] }, 'programme:1:1:2026-03-10')

  expect(await listerOperations(1)).toMatchObject([{ chambre_id: 101, nature: 'commencer', numero: 1 }])
  expect(await lireCache('programme:1:1:2026-03-10')).toBeUndefined()

  // Et cette version laisse la place à la suivante.
  const suivante = await openDB('mg-terrain', 4)
  expect(suivante.version).toBe(4)
  suivante.close()
})

it("n'attend pas un ancien onglet qui tient la base, et reprend dès qu'il est fermé", async () => {
  vi.stubGlobal('indexedDB', new IDBFactory())
  vi.resetModules()
  const { baseBloquee, lireCache, listerOperations } = await import('../src/hors-ligne/base')
  const ancienne = await openDB('mg-terrain', 2, {
    upgrade(db) {
      db.createObjectStore('operations', { keyPath: 'numero', autoIncrement: true })
      db.createObjectStore('cache')
    },
  })
  await ancienne.add('operations', nouvelle(101, { nature: 'commencer' }))

  expect(await lireCache('compte')).toBeUndefined()
  await expect(listerOperations(1)).rejects.toThrow()
  expect(baseBloquee.value).toBe(true)

  ancienne.close()
  await vi.waitFor(() => expect(baseBloquee.value).toBe(false))
  expect(await listerOperations(1)).toMatchObject([{ chambre_id: 101 }])
})

it("n'attend pas non plus quand le navigateur ne signale rien", async () => {
  vi.stubGlobal('indexedDB', { open: () => new IDBOpenDBRequest() })
  vi.resetModules()
  const { baseBloquee, lireCache } = await import('../src/hors-ligne/base')

  expect(await lireCache('compte')).toBeUndefined()
  expect(baseBloquee.value).toBe(true)
})
