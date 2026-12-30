import { defineStore } from 'pinia'
import { ref } from 'vue'
import { messageDe } from '../api/client'

export interface Avis {
  id: number
  ton: 'ok' | 'erreur'
  texte: string
}

export const useAvis = defineStore('avis', () => {
  const liste = ref<Avis[]>([])
  let suivant = 1

  function retirer(id: number) {
    liste.value = liste.value.filter((a) => a.id !== id)
  }
  function montrer(texte: string, ton: Avis['ton'] = 'ok') {
    const id = suivant++
    liste.value = [...liste.value.slice(-2), { id, ton, texte }]
    setTimeout(() => retirer(id), ton === 'ok' ? 3500 : 8000)
  }
  function erreur(e: unknown) {
    montrer(messageDe(e), 'erreur')
  }
  return { liste, montrer, erreur, retirer }
})
