<script setup lang="ts">
import { Check, CheckCheck, MessageSquarePlus, RotateCcw, Sparkles, Undo2 } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import type { ActionChambre } from '../hors-ligne/base'
import { type LigneAvecFiche, useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'
import FormulaireVerification from './FormulaireVerification.vue'

const props = defineProps<{ ligne: LigneAvecFiche; compact?: boolean }>()
const programme = useProgramme()
const session = useSession()

const statut = computed(() => props.ligne.fiche.statut)
const ouverts = computed(() => props.ligne.fiche.menages.filter((m) => m.fin === null))
const mien = computed(() => ouverts.value.some((m) => m.auteur?.utilisateur_id === session.utilisateurId))
const autres = computed(() =>
  ouverts.value.flatMap((m) => (m.auteur?.utilisateur_id === session.utilisateurId ? [] : [m.auteur?.nom ?? "quelqu'un"])),
)
const peutFaire = computed(() => programme.jourOuvert && session.peut('menages.faire'))
const peutVerifier = computed(() => !props.compact && programme.jourOuvert && session.peut('verifications.faire'))
const attendMenage = computed(() => statut.value === 'a_faire' || statut.value === 'a_refaire')
const termine = computed(() => statut.value === 'faite' || statut.value === 'verifiee')

/** La feuille de vérification, ouverte sur « prête » ou sur « à refaire ». */
const verification = ref<boolean | null>(null)

const agir = (action: ActionChambre) => programme.agir(props.ligne.chambre, action)
const marquerPrete = () => agir({ nature: 'verification', pret: true, note: '', signalements: [], photos_envoyees: 0 })
</script>

<template>
  <div v-if="(peutFaire && (!compact || mien || attendMenage)) || peutVerifier" class="space-y-3">
    <template v-if="peutFaire">
      <div v-if="mien && compact" class="grid grid-cols-3 gap-2">
        <button type="button" class="btn btn-rouge px-2" @click="agir({ nature: 'annuler' })">Annuler</button>
        <button type="button" class="btn btn-vert col-span-2" @click="agir({ nature: 'finir' })">
          <Check :size="20" aria-hidden="true" />Terminer
        </button>
      </div>
      <button v-else-if="mien" type="button" class="btn btn-principal min-h-14 w-full text-lg" @click="agir({ nature: 'finir' })">
        <Check :size="20" aria-hidden="true" />Terminer mon ménage
      </button>
      <button
        v-else-if="!compact || attendMenage"
        type="button"
        class="btn w-full"
        :class="[attendMenage && 'btn-principal', !compact && attendMenage && 'min-h-14 text-lg']"
        @click="agir({ nature: 'commencer' })"
      >
        <Sparkles :size="20" aria-hidden="true" />{{ autres.length ? 'Commencer aussi' : termine ? 'Refaire un ménage' : 'Commencer' }}
      </button>
      <button v-if="mien && !compact" type="button" class="btn w-full" @click="agir({ nature: 'annuler' })">
        <Undo2 :size="18" aria-hidden="true" />Annuler, commencé par erreur
      </button>
    </template>

    <div v-if="peutVerifier" class="border-t border-trait pt-3" role="group" aria-label="Vérification">
      <p v-if="ouverts.length" class="mb-2 text-sm text-discret">
        Vérifier terminera le ménage en cours{{ autres.length ? ` de ${autres.join(' et ')}` : '' }}.
      </p>
      <div class="grid grid-cols-2 gap-2">
        <button type="button" class="btn" :class="statut === 'faite' && 'btn-principal'" @click="marquerPrete">
          <CheckCheck :size="19" aria-hidden="true" />Prête
        </button>
        <button type="button" class="btn" @click="verification = false"><RotateCcw :size="18" aria-hidden="true" />À refaire</button>
        <button type="button" class="btn col-span-2" @click="verification = true">
          <MessageSquarePlus :size="18" aria-hidden="true" />Prête, avec une note ou un signalement
        </button>
      </div>
    </div>
    <FormulaireVerification v-if="verification !== null" :ligne :pret="verification" @fermer="verification = null" />
  </div>
</template>
