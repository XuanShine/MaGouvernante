import 'fake-indexeddb/auto'
import { openDB } from 'idb'
import { expect, it } from 'vitest'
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
