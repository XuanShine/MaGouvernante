import { describe, expect, it } from 'vitest'
import { projeter } from '../src/domaine/projection'
import type { Action } from '../src/hors-ligne/base'
import { AUTRE, MOI, a, brouillon, fiche, operation, programme, signalement, signaler, verifier } from './donnees'

const commencer: Action = { nature: 'commencer' }
const finir: Action = { nature: 'finir' }
const annuler: Action = { nature: 'annuler' }
const faire = (action: Action, heure: string) => operation(101, action, { effectue_le: a(heure) })

describe('projeter', () => {
  it('rend le programme tel quel quand rien n’attend', () => {
    const p = programme([fiche(101)])
    expect(projeter(p, [], MOI)).toBe(p)
    expect(projeter(p, [operation(101, commencer, { etat: 'refusee' })], MOI)).toBe(p)
  })

  it('enchaîne un ménage entier sans toucher au programme reçu', () => {
    const p = programme([fiche(101), fiche(102)])
    const enCours = projeter(p, [faire(commencer, '09:00')], MOI).fiches[0]
    expect(enCours).toMatchObject({ statut: 'en_cours', prete: false, menages: [{ auteur: MOI, fin: null }] })

    const vue = projeter(p, [faire(commencer, '09:00'), faire(finir, '09:25')], MOI)
    expect(vue.fiches[0]).toMatchObject({ statut: 'faite', prete: true, menages: [{ debut: a('09:00'), fin: a('09:25') }] })
    expect(vue.fiches[1]).toEqual(p.fiches[1])
    expect(p.fiches[0]).toEqual(fiche(101))
  })

  it('la chambre reste en cours tant que l’autre personne n’a pas fini', () => {
    const menages = [{ id: 5, auteur: AUTRE, debut: a('08:50'), fin: null }]
    const p = programme([fiche(101, { menages, statut: 'en_cours' })])
    expect(projeter(p, [faire(commencer, '09:00'), faire(finir, '09:25')], MOI).fiches[0]).toMatchObject({
      statut: 'en_cours',
      menages: [{ auteur: AUTRE, fin: null }, { auteur: MOI, fin: a('09:25') }],
    })
  })

  it('une vérification clôt les ménages en cours, et la dernière compte', () => {
    const menages = [{ id: 5, auteur: AUTRE, debut: a('08:50'), fin: null }]
    const p = programme([fiche(101, { menages, statut: 'en_cours' })])
    const refus = faire(verifier(false, 'Poussière'), '09:10')
    expect(projeter(p, [refus], MOI).fiches[0]).toMatchObject({
      statut: 'a_refaire',
      menages: [{ fin: a('09:10') }],
      verifications: [{ pret: false, note: 'Poussière', auteur: MOI }],
    })
    expect(projeter(p, [refus, faire(verifier(true), '09:40')], MOI).fiches[0]).toMatchObject({ statut: 'verifiee', prete: true })
  })

  it('annule un ménage commencé par erreur, et seulement le sien', () => {
    const p = programme([fiche(101)])
    expect(projeter(p, [faire(commencer, '09:00'), faire(annuler, '09:01')], MOI).fiches[0]).toMatchObject({ statut: 'a_faire', menages: [] })
    const autre = [{ id: 5, auteur: AUTRE, debut: a('08:50'), fin: null }]
    expect(projeter(programme([fiche(101, { menages: autre })]), [faire(annuler, '09:01')], MOI).fiches[0].menages).toEqual(autre)
  })

  it('coche « parti » et « ne pas déranger »', () => {
    const p = programme([fiche(101)])
    const vue = projeter(p, [faire({ nature: 'cocher', champs: { parti: true } }, '09:00'), faire({ nature: 'cocher', champs: { ne_pas_deranger: true } }, '09:01')], MOI)
    expect(vue.fiches[0]).toMatchObject({ parti: true, ne_pas_deranger: true, statut: 'ne_pas_deranger' })
  })

  it('appliquer deux fois la même chose ne change rien', () => {
    const operations = [
      faire(commencer, '09:00'),
      faire(finir, '09:25'),
      faire(verifier(false, 'Poussière', [brouillon('Fuite')]), '09:30'),
      operation(null, signaler(brouillon('Ascenseur')), { effectue_le: a('09:35') }),
    ]
    const une = projeter(programme([fiche(101)]), operations, MOI)
    expect(une.signalements).toHaveLength(2)
    expect(projeter(une, operations, MOI)).toEqual(une)
    // Le serveur écrit le même instant autrement.
    const recu = JSON.parse(JSON.stringify(une).replaceAll('.000Z', '+00:00')) as typeof une
    const vue = projeter(recu, operations, MOI)
    expect(vue.signalements).toHaveLength(2)
    expect(vue.fiches[0]).toMatchObject({ statut: 'a_refaire', menages: [{}], verifications: [{}] })
    expect(vue.fiches[0].menages).toHaveLength(1)
    expect(vue.fiches[0].verifications).toHaveLength(1)
  })

  it('montre un signalement avant son envoi, les urgents d’abord, sans changer la chambre', () => {
    const p = programme([fiche(101)], { signalements: [signalement(7, { urgent: true })] })
    const vue = projeter(p, [operation(101, signaler(brouillon('Ampoule'))), operation(null, signaler(brouillon('Fuite', { urgent: true })))], MOI)
    expect(vue.signalements.map((s) => [s.note, s.chambre_nom])).toEqual([['Fuite', null], ['Signalement 7', null], ['Ampoule', '101']])
    expect(vue.signalements.filter((s) => s.id < 0)).toHaveLength(2)
    expect(vue.fiches).toEqual(p.fiches)
  })

  it('ignore les actions d’un autre jour ou d’un autre hôtel, mais garde leurs signalements du même hôtel', () => {
    const p = programme([fiche(101)])
    const vue = projeter(p, [
      operation(101, verifier(true, '', [brouillon('Fuite')]), { jour: '2026-03-09' }),
      operation(101, commencer, { hotel_id: 2 }),
      operation(null, signaler(brouillon('Ailleurs')), { hotel_id: 2 }),
    ], MOI)
    expect(vue.fiches).toEqual(p.fiches)
    expect(vue.signalements.map((s) => s.note)).toEqual(['Fuite'])
  })

  it('ne crée rien pour une chambre sans fiche', () => {
    expect(projeter(programme([fiche(101)]), [operation(102, commencer)], MOI).fiches).toHaveLength(1)
  })
})
