<script setup lang="ts">
import { GripVertical } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, ref, useTemplateRef, watch } from 'vue'
import type { Chambre } from '../api/types'
import { deplacer, rangApres } from '../domaine/rangement'

/**
 * Les chambres d'un étage, à ranger en les glissant : à la souris par toute la tuile, au doigt par la
 * poignée (ailleurs, le doigt fait défiler la page), au clavier avec les flèches sur la poignée.
 *
 * Pendant le geste, les tuiles bougent par `transform` seulement. Elles ont toutes la même taille : leurs
 * places, mesurées au départ, restent donc valables jusqu'au bout.
 */
const props = defineProps<{ chambres: Chambre[] }>()
const emit = defineEmits<{ ouvrir: [chambre: Chambre]; ranger: [ids: number[]] }>()

/** En pixels : en dessous, c'est un clic. */
const SEUIL = 5
/** Près du haut ou du bas de l'écran, la page défile. De quoi dépasser l'en-tête et le menu du bas. */
const BORD = 90

const actives = computed(() => props.chambres.filter((c) => !c.archivee))
const archivees = computed(() => props.chambres.filter((c) => c.archivee))
const grille = useTemplateRef('grille')
const annonce = ref('')
const geste = ref<{ de: number; vers: number; dx: number; dy: number; places: { x: number; y: number }[] } | null>(null)

let arreter = () => {}
let vientDeGlisser = false
onBeforeUnmount(() => arreter())
watch(() => props.chambres, () => arreter())

const tuiles = () => [...grille.value!.children].slice(0, actives.value.length) as HTMLElement[]

function saisir(debut: PointerEvent, de: number) {
  const poignee = (debut.target as Element).closest('[data-poignee]')
  if (debut.button !== 0 || actives.value.length < 2 || (debut.pointerType !== 'mouse' && !poignee)) return
  arreter()
  const tuile = debut.currentTarget as HTMLElement
  const ecoutes = new AbortController()
  let doigt = { x: debut.clientX, y: debut.clientY }
  let image = 0
  // Par rapport à la grille et non à l'écran : la page peut défiler pendant le geste.
  const dansGrille = () => {
    const cadre = grille.value!.getBoundingClientRect()
    return { x: doigt.x - cadre.left, y: doigt.y - cadre.top }
  }
  const origine = dansGrille()

  arreter = () => {
    ecoutes.abort()
    cancelAnimationFrame(image)
    geste.value = null
    arreter = () => {}
  }

  function suivre() {
    const { x, y } = dansGrille()
    const places = geste.value!.places
    const [dx, dy] = [x - origine.x, y - origine.y]
    const distance = (p: { x: number; y: number }) => Math.hypot(p.x - places[de].x - dx, p.y - places[de].y - dy)
    const vers = places.reduce((proche, p, rang) => (distance(p) < distance(places[proche]) ? rang : proche), 0)
    geste.value = { de, vers, dx, dy, places }
    const depasse = Math.min(0, doigt.y - BORD) + Math.max(0, doigt.y - (innerHeight - BORD))
    if (depasse) scrollBy(0, Math.max(-14, Math.min(14, depasse / 5)))
    image = requestAnimationFrame(suivre)
  }

  const ecouter = <T extends 'pointermove' | 'pointerup' | 'pointercancel'>(type: T, action: (e: PointerEvent) => void) =>
    addEventListener(type, (e) => e.pointerId === debut.pointerId && action(e), { signal: ecoutes.signal })

  ecouter('pointermove', (e) => {
    doigt = { x: e.clientX, y: e.clientY }
    if (geste.value || Math.hypot(doigt.x - debut.clientX, doigt.y - debut.clientY) < SEUIL) return
    vientDeGlisser = true
    // Pas avant : la tuile recevrait le clic à la place du bouton.
    tuile.setPointerCapture(e.pointerId)
    geste.value = { de, vers: de, dx: 0, dy: 0, places: tuiles().map((t) => ({ x: t.offsetLeft, y: t.offsetTop })) }
    suivre()
  })
  ecouter('pointerup', () => {
    const vers = geste.value?.vers ?? de
    arreter()
    deposer(de, vers)
  })
  ecouter('pointercancel', () => arreter())
  addEventListener('keydown', (e) => e.key === 'Escape' && arreter(), { signal: ecoutes.signal })
}

function deposer(de: number, vers: number) {
  if (vers === de) return
  annonce.value = `Chambre ${actives.value[de].nom} : place ${vers + 1} sur ${actives.value.length}`
  emit('ranger', deplacer(actives.value, de, vers).map((c) => c.id))
}

async function auClavier(e: KeyboardEvent, de: number) {
  const dernier = actives.value.length - 1
  const haut = tuiles()[0].offsetTop
  const colonnes = tuiles().filter((t) => t.offsetTop === haut).length
  const cibles: Record<string, number> = {
    ArrowLeft: de - 1,
    ArrowRight: de + 1,
    ArrowUp: de - colonnes,
    ArrowDown: de + colonnes,
    Home: 0,
    End: dernier,
  }
  if (!(e.key in cibles) || geste.value) return
  e.preventDefault()
  const vers = cibles[e.key]
  if (vers < 0 || vers > dernier) return
  deposer(de, vers)
  await nextTick()
  tuiles()[vers].querySelector<HTMLElement>('[data-poignee]')?.focus()
}

function style(rang: number) {
  const g = geste.value
  if (!g) return undefined
  if (rang === g.de) return { transform: `translate(${g.dx}px, ${g.dy}px)` }
  const [ici, la] = [g.places[rang], g.places[rangApres(rang, g.de, g.vers)]]
  return { transform: `translate(${la.x - ici.x}px, ${la.y - ici.y}px)` }
}

/** Lâcher la souris après un geste produit un clic, qui ouvrirait la chambre. */
function filtrerClic(e: MouseEvent) {
  if (vientDeGlisser && e.detail) e.stopPropagation()
  vientDeGlisser = false
}
</script>

<template>
  <div>
    <div
      ref="grille"
      class="relative grid auto-rows-fr grid-cols-[repeat(auto-fill,minmax(8.5rem,1fr))] gap-2 select-none"
      @pointerdown.capture="vientDeGlisser = false"
      @click.capture="filtrerClic"
    >
      <div
        v-for="(ch, rang) in actives"
        :key="ch.id"
        class="flex min-h-14 rounded-lg border bg-white"
        :class="[
          geste?.de === rang ? 'z-10 cursor-grabbing border-marine shadow-lg' : 'border-trait',
          geste ? geste.de !== rang && 'transition-transform duration-150' : 'hover:border-marine',
        ]"
        :style="style(rang)"
        @pointerdown="saisir($event, rang)"
      >
        <button
          v-if="actives.length > 1"
          type="button"
          data-poignee
          class="grid w-10 shrink-0 touch-none place-items-center rounded-l-lg text-discret"
          :class="geste ? 'cursor-grabbing' : 'cursor-grab'"
          :aria-label="`Déplacer la chambre ${ch.nom}`"
          aria-description="Avec les flèches du clavier"
          @keydown="auClavier($event, rang)"
        >
          <GripVertical :size="19" aria-hidden="true" />
        </button>
        <button type="button" class="min-w-0 flex-1 rounded-lg py-1.5 pr-2 text-left" :class="actives.length < 2 && 'pl-3'" @click="emit('ouvrir', ch)">
          <span class="block truncate font-porte text-2xl leading-none font-semibold">{{ ch.nom }}</span>
          <span class="block truncate text-sm text-discret">{{ ch.type ?? '—' }}</span>
        </button>
      </div>
      <button v-for="ch in archivees" :key="ch.id" type="button" class="min-h-14 rounded-lg border border-dashed border-trait px-3 py-1.5 text-left text-discret hover:border-marine" @click="emit('ouvrir', ch)">
        <span class="block truncate font-porte text-2xl leading-none font-semibold">{{ ch.nom }}</span>
        <span class="block text-sm">Archivée</span>
      </button>
    </div>
    <p class="sr-only" aria-live="polite">{{ annonce }}</p>
  </div>
</template>
