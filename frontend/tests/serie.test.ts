import { describe, expect, it } from 'vitest'
import { SERIE_MAX, resumer, serie } from '../src/domaine/serie'

describe('une série de chambres', () => {
  it('va du premier au dernier compris', () => {
    expect(serie('101', '104')).toEqual(['101', '102', '103', '104'])
    expect(serie('7', '7')).toEqual(['7'])
  })

  it('garde les zéros du premier numéro', () => {
    expect(serie('001', '003')).toEqual(['001', '002', '003'])
    expect(serie('98', '101')).toEqual(['98', '99', '100', '101'])
  })

  it('saute un numéro sur deux, et ceux dont on ne veut pas', () => {
    expect(serie('101', '107', 2)).toEqual(['101', '103', '105', '107'])
    expect(serie('011', '015', 1, ['13', '014'])).toEqual(['011', '012', '015'])
  })

  it('est vide tant que la saisie n’a pas de sens', () => {
    for (const [a, b] of [['', '104'], ['101', ''], ['104', '101'], ['A1', 'A3'], ['1.5', '3']]) expect(serie(a, b)).toEqual([])
  })

  it('ne s’emballe pas', () => {
    expect(serie('1', '999999999')).toHaveLength(SERIE_MAX + 1)
  })

  it('se résume', () => {
    expect(resumer(['1', '2'])).toBe('1, 2')
    expect(resumer(serie('101', '120'))).toBe('101, 102, 103 … 120')
  })
})
