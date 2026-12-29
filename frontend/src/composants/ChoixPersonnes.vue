<script setup lang="ts">
/** Liste déroulante à cases à cocher : confier une chambre, un étage ou une sélection à une ou plusieurs personnes. */
import { ChevronDown } from 'lucide-vue-next'
import { computed, onBeforeUnmount, ref, useId, useTemplateRef } from 'vue'
import type { Personne } from '../api/types'
import { type Changement, type Presence, presence } from '../domaine/repartition'

// Le style demandé par l'écran s'applique au bouton.
defineOptions({ inheritAttrs: false })
const props = defineProps<{
  personnes: Personne[]
  /** Pour chaque chambre concernée, les personnes déjà prévues. */
  chambres: number[][]
  /** Dit de quoi il s'agit, en tête de liste et aux lecteurs d'écran. */
  titre: string
  /** Avec ce texte, rien ne change avant d'avoir touché le bouton. Sinon chaque case agit aussitôt. */
  confirmer?: string
  disabled?: boolean
}>()
const emit = defineEmits<{ change: [Changement] }>()

const id = useId()
const bouton = useTemplateRef('bouton')
const panneau = useTemplateRef('panneau')
const ouvert = ref(false)
const position = ref<Record<string, string>>({})
/** Cases touchées, pas encore confirmées. */
const touchees = ref(new Map<number, boolean>())

const cases = computed(() =>
  props.personnes.map((personne) => {
    const touchee = touchees.value.get(personne.utilisateur_id)
    const etat: Presence =
      touchee === undefined ? presence(personne.utilisateur_id, props.chambres) : touchee ? 'toutes' : 'aucune'
    return { ...personne, etat }
  }),
)

function envoyer(coches: Iterable<[number, boolean]>) {
  const liste = [...coches]
  const ids = (voulu: boolean) => liste.filter(([, coche]) => coche === voulu).map(([personne]) => personne)
  emit('change', { ajouter: ids(true), retirer: ids(false) })
}
function cocher(personne: number, coche: boolean) {
  if (props.confirmer) touchees.value.set(personne, coche)
  else envoyer([[personne, coche]])
}
function toutDecocher() {
  const cochees = cases.value.filter((c) => c.etat !== 'aucune').map((c): [number, boolean] => [c.utilisateur_id, false])
  if (props.confirmer) touchees.value = new Map([...touchees.value, ...cochees])
  else envoyer(cochees)
}
function valider() {
  envoyer(touchees.value)
  fermer()
}

// ── Ouvrir et fermer ──
// `popover` passe devant tout, même dans une fenêtre, et se ferme en touchant ailleurs ou avec Échap.
// Un navigateur qui l'ignore affiche simplement la liste sous le bouton.
const natif = 'popover' in HTMLElement.prototype

/** Où était le bouton à l'ouverture. */
let hauteur = 0

function surOuverture(evenement: Event) {
  if ((evenement as ToggleEvent).newState === 'open') ouvrir()
  else refermer()
}
function ouvrir() {
  const cadre = bouton.value!.getBoundingClientRect()
  const largeur = Math.min(Math.max(cadre.width, 272), innerWidth - 16)
  const dessous = innerHeight - cadre.bottom - 12
  const dessus = cadre.top - 12
  const versLeBas = dessous >= 300 || dessous >= dessus
  position.value = {
    left: `${Math.min(cadre.left, innerWidth - largeur - 8)}px`,
    width: `${largeur}px`,
    maxHeight: `${versLeBas ? dessous : dessus}px`,
    ...(versLeBas ? { top: `${cadre.bottom + 4}px` } : { bottom: `${innerHeight - cadre.top + 4}px` }),
  }
  hauteur = cadre.top
  touchees.value = new Map()
  ouvert.value = true
  // La liste ne suit pas le bouton : si la page défile, elle se ferme, comme une liste du téléphone.
  if (natif) addEventListener('scroll', surDefilement, { capture: true, passive: true })
}
function refermer() {
  ouvert.value = false
  removeEventListener('scroll', surDefilement, { capture: true })
}
function fermer() {
  if (natif) panneau.value?.hidePopover()
  else refermer()
}
function surDefilement() {
  // La fin du défilement qui précède le toucher arrive parfois juste après : le bouton, lui, n'a pas bougé.
  if (Math.abs(bouton.value!.getBoundingClientRect().top - hauteur) > 4) fermer()
}
function sansPopover() {
  if (natif) return
  if (ouvert.value) refermer()
  else ouvrir()
}
onBeforeUnmount(refermer)
</script>

<template>
  <button
    ref="bouton"
    type="button"
    :popovertarget="id"
    :aria-label="titre"
    :aria-expanded="ouvert"
    :disabled
    v-bind="$attrs"
    class="flex items-center gap-2 text-left"
    @click="sansPopover"
  >
    <span class="min-w-0 flex-1 truncate"><slot /></span>
    <ChevronDown :size="18" class="shrink-0" aria-hidden="true" />
  </button>
  <div
    v-if="natif || ouvert"
    :id
    ref="panneau"
    popover
    role="group"
    :aria-label="titre"
    class="inset-auto flex-col overflow-hidden rounded-xl border border-trait bg-white text-base font-normal text-encre shadow-xl open:flex"
    :style="natif ? position : undefined"
    @beforetoggle="surOuverture"
  >
    <template v-if="ouvert">
      <p class="border-b border-trait px-3 py-2 text-sm font-medium text-discret">{{ titre }}</p>
      <div class="min-h-0 flex-1 overflow-y-auto py-1">
        <label v-for="c in cases" :key="c.utilisateur_id" class="flex min-h-11 items-center gap-3 px-3 hover:bg-marine-clair">
          <input
            type="checkbox"
            class="size-5 shrink-0 accent-marine"
            :checked="c.etat === 'toutes'"
            :indeterminate="c.etat === 'partie'"
            @change="cocher(c.utilisateur_id, ($event.target as HTMLInputElement).checked)"
          />
          <span class="min-w-0 flex-1 truncate">{{ c.nom }}</span>
          <span v-if="c.etat === 'partie'" class="text-sm text-discret">en partie</span>
        </label>
        <p v-if="!cases.length" class="px-3 py-2 text-discret">Personne dans l'équipe ne fait le ménage.</p>
      </div>
      <div class="flex gap-2 border-t border-trait p-2">
        <button type="button" class="btn flex-1 text-sm" :disabled="cases.every((c) => c.etat === 'aucune')" @click="toutDecocher">Personne</button>
        <button v-if="confirmer" type="button" class="btn btn-principal flex-1" :disabled="!touchees.size" @click="valider">{{ confirmer }}</button>
        <button v-else type="button" class="btn btn-principal flex-1 text-sm" @click="fermer">OK</button>
      </div>
    </template>
  </div>
</template>
