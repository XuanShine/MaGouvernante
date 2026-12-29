<script setup lang="ts">
import { computed } from 'vue'
import type { StatutMenage } from '../api/types'
import { STATUTS, verbe } from '../domaine/libelles'
import { type Ligne, useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'
import { demander } from './confirmation'

const props = defineProps<{ ligne: Ligne; compact?: boolean }>()
const programme = useProgramme()
const session = useSession()

const statut = computed(() => props.ligne.fiche.statut)
const etapes = computed(() => {
  const { jour } = props.ligne.fiche
  const bonJour =
    jour === programme.aujourdhui || (jour < programme.aujourdhui && session.peut('programme.gerer'))
  const suite = bonJour && !props.ligne.chambre.hors_service ? programme.etapes(statut.value) : undefined
  return suite?.principale || (!props.compact && suite?.autres.length) ? suite : undefined
})

async function passer(vers: StatutMenage) {
  let commentaire = ''
  // Renvoyer une chambre au ménage sans dire pourquoi oblige la personne à deviner.
  if (statut.value === 'a_controler' && vers === 'a_faire') {
    const reponse = await demander({
      titre: `Chambre ${props.ligne.chambre.nom} à refaire`,
      saisie: 'Ce qui est à reprendre',
      oui: 'Renvoyer au ménage',
    })
    if (reponse === null) return
    commentaire = reponse
  }
  await programme.changerStatut(props.ligne, vers, commentaire)
}
</script>

<template>
  <div v-if="etapes" class="space-y-2">
    <button
      v-if="etapes.principale"
      type="button"
      class="btn w-full"
      :class="[etapes.principale !== 'a_faire' && 'btn-principal', !compact && 'min-h-14 text-lg']"
      @click="passer(etapes.principale)"
    >
      <component :is="STATUTS[etapes.principale].icone" :size="20" aria-hidden="true" />
      {{ verbe(statut, etapes.principale) }}
    </button>
    <div v-if="!compact && etapes.autres.length" class="flex flex-wrap gap-2">
      <button v-for="vers in etapes.autres" :key="vers" type="button" class="btn flex-1 basis-40" @click="passer(vers)">
        <component :is="STATUTS[vers].icone" :size="18" aria-hidden="true" />{{ verbe(statut, vers) }}
      </button>
    </div>
  </div>
</template>
