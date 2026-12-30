<script setup lang="ts">
import { ListPlus, Pencil, Plus } from 'lucide-vue-next'
import { computed, reactive, ref } from 'vue'
import { api, obtenir } from '../../api/client'
import type { Chambre, ChambresCreation, Etage } from '../../api/types'
import Bascule from '../../composants/Bascule.vue'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import Feuille from '../../composants/Feuille.vue'
import GrilleChambres from '../../composants/GrilleChambres.vue'
import { demander } from '../../composants/confirmation'
import { useEnvoi } from '../../composants/envoi'
import { useLecture } from '../../composants/lecture'
import { pluriel } from '../../domaine/lignes'
import { ranger } from '../../domaine/rangement'
import { SERIE_MAX, resumer, serie } from '../../domaine/serie'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

const session = useSession()
const avis = useAvis()
const { enCours, message, champs, envoyer } = useEnvoi()
const { donnees, erreur, relire } = useLecture(async (hotel_id) => {
  const path = { hotel_id }
  const [etages, chambres] = await Promise.all([
    obtenir(api.GET('/hotels/{hotel_id}/etages', { params: { path } })),
    obtenir(api.GET('/hotels/{hotel_id}/chambres', { params: { path, query: { archivees: true } } })),
  ])
  return { etages, chambres }
})
const montrerArchivees = ref(false)
const nombreArchivees = computed(() => donnees.value?.chambres.filter((c) => c.archivee).length ?? 0)
const chambresDe = (etage: Etage) =>
  donnees.value?.chambres.filter((c) => c.etage_id === etage.id && (montrerArchivees.value || !c.archivee)) ?? []

// ── Étage ──
const etage = ref<{ id?: number; numero: number | ''; libelle: string } | null>(null)
function ouvrirEtage(e?: Etage) {
  message.value = ''
  const suivant = Math.max(-1, ...(donnees.value?.etages.map((x) => x.numero) ?? [])) + 1
  etage.value = e ? { ...e } : { numero: suivant, libelle: suivant ? `${suivant}${suivant === 1 ? 'er' : 'e'} étage` : 'Rez-de-chaussée' }
}
async function enregistrerEtage() {
  const { id, numero, libelle } = etage.value!
  const path = { hotel_id: session.hotel!.id }
  const body = { numero: Number(numero), libelle: libelle.trim() }
  const ok = await envoyer(() =>
    obtenir<Etage>(
      id
        ? api.PATCH('/hotels/{hotel_id}/etages/{etage_id}', { params: { path: { ...path, etage_id: id } }, body })
        : api.POST('/hotels/{hotel_id}/etages', { params: { path }, body }),
    ),
  )
  if (ok) etage.value = null
  void relire()
}
async function supprimerEtage(id: number) {
  if ((await demander({ titre: 'Supprimer cet étage ?', oui: 'Supprimer', danger: true })) === null) return
  const params = { path: { hotel_id: session.hotel!.id, etage_id: id } }
  if (await envoyer(() => obtenir(api.DELETE('/hotels/{hotel_id}/etages/{etage_id}', { params })))) etage.value = null
  void relire()
}

// ── Ordre des chambres ──
/** Par étage, le dernier ordre voulu et pas encore envoyé : plusieurs gestes rapides ne font qu'un envoi. */
const aRanger = new Map<number, number[]>()
let envoiEnCours = false
function rangerEtage(etage_id: number, ids: number[]) {
  const avant = donnees.value!
  donnees.value = { ...avant, chambres: ranger(avant.chambres, ids) }
  aRanger.set(etage_id, ids)
  if (!envoiEnCours) void envoyerRangement(avant.chambres)
}
async function envoyerRangement(enregistrees: Chambre[]) {
  const hotel_id = session.hotel!.id
  envoiEnCours = true
  try {
    for (const [etage_id, chambres] of aRanger) {
      aRanger.delete(etage_id)
      const params = { path: { hotel_id, etage_id } }
      await obtenir(api.PUT('/hotels/{hotel_id}/etages/{etage_id}/ordre', { params, body: { chambres } }))
      enregistrees = ranger(enregistrees, chambres)
    }
  } catch (e) {
    aRanger.clear()
    avis.erreur(e)
    if (hotel_id === session.hotel?.id && donnees.value) donnees.value = { ...donnees.value, chambres: enregistrees }
    void relire()
  } finally {
    envoiEnCours = false
  }
}

// ── Chambre ──
type Nombre = number | ''
const enEdition = ref<Chambre | 'nouvelle' | 'serie' | null>(null)
const c = reactive({
  etage_id: 0,
  nom: '',
  type: '',
  lits: '',
  capacite: '' as Nombre,
  equipements: '',
  notes: '',
  duree_recouche_min: '' as Nombre,
  duree_depart_min: '' as Nombre,
  reference_externe: '',
  archivee: false,
})
const s = reactive({ depart: '', fin: '', pas: 1, sauf: '' })
function ouvrirChambre(quoi: Chambre | 'nouvelle' | 'serie', etage_id = typeof quoi === 'object' ? quoi.etage_id : 0) {
  message.value = ''
  champs.value = {}
  enEdition.value = quoi
  const chambre = typeof quoi === 'object' ? quoi : null
  Object.assign(s, { depart: '', fin: '', pas: 1, sauf: '' })
  Object.assign(c, {
    etage_id,
    nom: chambre?.nom ?? '',
    type: chambre?.type ?? '',
    lits: chambre?.lits ?? '',
    capacite: chambre?.capacite ?? '',
    equipements: chambre?.equipements.join(', ') ?? '',
    notes: chambre?.notes ?? '',
    duree_recouche_min: chambre?.duree_recouche_min ?? '',
    duree_depart_min: chambre?.duree_depart_min ?? '',
    reference_externe: chambre?.reference_externe ?? '',
    archivee: chambre?.archivee ?? false,
  })
}
const morceaux = (texte: string) => texte.split(',').map((x) => x.trim()).filter(Boolean)
const nombre = (n: Nombre) => (n === '' ? null : n)


// ── Plusieurs chambres ──
const prises = computed(() => new Set(donnees.value?.chambres.filter((x) => !x.archivee).map((x) => x.nom)))
const numeros = computed(() => serie(s.depart.trim(), s.fin.trim(), s.pas, morceaux(s.sauf)))
const aCreer = computed(() => numeros.value.filter((n) => !prises.value.has(n)))
const dejaLa = computed(() => numeros.value.filter((n) => prises.value.has(n)))
const souci = computed(() => {
  if (!s.depart.trim() || !s.fin.trim()) return ''
  if (numeros.value.length > SERIE_MAX) return `${SERIE_MAX} chambres au plus à la fois.`
  if (!numeros.value.length) return 'Le numéro de fin doit venir après le numéro de départ.'
  return ''
})
const nouvelles = computed(() => (enEdition.value === 'serie' ? aCreer.value : morceaux(c.nom)))

async function enregistrerChambre() {
  const chambre = enEdition.value
  const path = { hotel_id: session.hotel!.id }
  const noms = nouvelles.value
  const commun: Omit<ChambresCreation, 'noms'> = {
    etage_id: c.etage_id,
    type: c.type.trim() || null,
    lits: c.lits.trim() || null,
    capacite: nombre(c.capacite),
    equipements: morceaux(c.equipements),
    notes: c.notes.trim(),
    duree_recouche_min: nombre(c.duree_recouche_min),
    duree_depart_min: nombre(c.duree_depart_min),
  }
  const reference_externe = c.reference_externe.trim() || null
  const ok = await envoyer(() => {
    if (typeof chambre === 'object') {
      const params = { path: { ...path, chambre_id: chambre!.id } }
      const body = { ...commun, reference_externe, nom: c.nom.trim(), archivee: c.archivee }
      return obtenir(api.PATCH('/hotels/{hotel_id}/chambres/{chambre_id}', { params, body }))
    }
    if (noms.length > 1) return obtenir(api.POST('/hotels/{hotel_id}/chambres/lot', { params: { path }, body: { ...commun, noms } }))
    return obtenir(api.POST('/hotels/{hotel_id}/chambres', { params: { path }, body: { ...commun, reference_externe, nom: noms[0] ?? '' } }))
  })
  void relire()
  if (!ok) return
  enEdition.value = null
  avis.montrer(noms.length > 1 && typeof chambre === 'string' ? `${noms.length} chambres ajoutées` : 'Enregistré')
}
</script>

<template>
  <EnTeteReglage titre="Chambres et étages">
    <button type="button" class="btn btn-principal" @click="ouvrirEtage()"><Plus :size="19" />Étage</button>
  </EnTeteReglage>
  <p v-if="erreur" role="alert" class="mb-3 text-alerte">{{ erreur }}</p>
  <p v-if="donnees && !donnees.etages.length" class="carte p-8 text-center">Commencez par créer un étage, puis ajoutez-y ses chambres.</p>
  <Bascule v-if="nombreArchivees" v-model="montrerArchivees" :nom="`Montrer les chambres archivées (${nombreArchivees})`" class="mb-2" />

  <p v-if="donnees?.chambres.length" class="mb-3 text-discret">Faites glisser les chambres dans l'ordre où l'équipe les parcourt.</p>

  <section v-for="e in donnees?.etages" :key="e.id" class="carte mb-4 p-4">
    <div class="mb-3 flex flex-wrap items-center gap-1">
      <h2 class="font-semibold">{{ e.libelle }}</h2>
      <button type="button" class="btn-icone" :aria-label="`Modifier ${e.libelle}`" @click="ouvrirEtage(e)"><Pencil :size="17" /></button>
      <span class="flex-1" />
      <span class="flex gap-2">
        <button type="button" class="btn" @click="ouvrirChambre('nouvelle', e.id)"><Plus :size="18" />Une chambre</button>
        <button type="button" class="btn" @click="ouvrirChambre('serie', e.id)"><ListPlus :size="19" />Plusieurs</button>
      </span>
    </div>
    <GrilleChambres v-if="chambresDe(e).length" :chambres="chambresDe(e)" @ouvrir="ouvrirChambre" @ranger="(ids) => rangerEtage(e.id, ids)" />
    <span v-else class="text-discret">Aucune chambre.</span>
  </section>

  <Feuille v-if="etage" :titre="etage.id ? 'Modifier l\'étage' : 'Nouvel étage'" @fermer="etage = null">
    <form class="space-y-4" @submit.prevent="enregistrerEtage">
      <Champ nom="Numéro" :erreur="champs.numero"><input v-model.number="etage.numero" type="number" min="-10" max="200" required class="saisie" /></Champ>
      <Champ nom="Nom affiché" :erreur="champs.libelle"><input v-model="etage.libelle" required maxlength="80" class="saisie" /></Champ>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <div class="flex gap-2">
        <button v-if="etage.id" type="button" class="btn btn-danger" :disabled="enCours" @click="supprimerEtage(etage.id)">Supprimer</button>
        <button class="btn btn-principal flex-1" :disabled="enCours">Enregistrer</button>
      </div>
    </form>
  </Feuille>

  <Feuille v-if="enEdition" :titre="enEdition === 'nouvelle' ? 'Nouvelle chambre' : enEdition === 'serie' ? 'Ajouter plusieurs chambres' : `Chambre ${enEdition.nom}`" large @fermer="enEdition = null">
    <form class="space-y-4" @submit.prevent="enregistrerChambre">
      <template v-if="enEdition === 'serie'">
        <div class="grid grid-cols-2 gap-3">
          <Champ nom="Numéro de départ"><input v-model="s.depart" class="saisie" required inputmode="numeric" pattern="\s*\d{1,9}\s*" title="Un nombre" autocomplete="off" placeholder="101" /></Champ>
          <Champ nom="Numéro de fin"><input v-model="s.fin" class="saisie" required inputmode="numeric" pattern="\s*\d{1,9}\s*" title="Un nombre" autocomplete="off" placeholder="120" /></Champ>
          <Champ nom="Numéros à créer">
            <select v-model="s.pas" class="saisie"><option :value="1">Tous</option><option :value="2">Un sur deux</option></select>
          </Champ>
          <Champ nom="Sauf"><input v-model="s.sauf" class="saisie" autocomplete="off" placeholder="113, 114" /></Champ>
        </div>
        <div v-if="souci || numeros.length" class="rounded-lg bg-marine-clair px-3 py-2" aria-live="polite">
          <p v-if="souci" class="font-medium text-alerte">{{ souci }}</p>
          <template v-else>
            <p class="font-medium">{{ aCreer.length ? `${pluriel(aCreer.length, 'chambre')} : ${resumer(aCreer)}` : 'Rien à ajouter' }}</p>
            <p v-if="dejaLa.length" class="text-sm">Déjà dans l'hôtel, laissées telles quelles : {{ resumer(dejaLa) }}</p>
          </template>
        </div>
        <p class="border-t border-trait pt-3 text-sm text-discret">Ce qui suit sera le même pour toutes. Vous pourrez ensuite corriger chaque chambre.</p>
      </template>
      <Champ v-else nom="Numéro ou nom" :aide="enEdition === 'nouvelle' ? 'Ou plusieurs noms : Jasmin, Mimosa' : undefined" :erreur="champs.nom ?? champs.noms"><input v-model="c.nom" class="saisie" required autocomplete="off" /></Champ>
      <div class="grid grid-cols-2 gap-3">
        <Champ nom="Étage">
          <select v-model="c.etage_id" class="saisie"><option v-for="e in donnees?.etages" :key="e.id" :value="e.id">{{ e.libelle }}</option></select>
        </Champ>
        <Champ nom="Capacité"><input v-model.number="c.capacite" type="number" min="0" max="50" class="saisie" /></Champ>
        <Champ nom="Type"><input v-model="c.type" class="saisie" maxlength="80" placeholder="Double Supérieure" /></Champ>
        <Champ nom="Lits"><input v-model="c.lits" class="saisie" maxlength="80" placeholder="1 lit 160" /></Champ>
        <Champ nom="Durée d'un départ (min)"><input v-model.number="c.duree_depart_min" type="number" min="0" max="600" class="saisie" /></Champ>
        <Champ nom="Durée d'une recouche (min)"><input v-model.number="c.duree_recouche_min" type="number" min="0" max="600" class="saisie" /></Champ>
      </div>
      <Champ nom="Équipements" aide="Séparés par des virgules"><input v-model="c.equipements" class="saisie" placeholder="Douche, Balcon" /></Champ>
      <Champ nom="Particularités pour le ménage"><textarea v-model="c.notes" class="saisie" rows="2" maxlength="2000" /></Champ>
      <details v-if="typeof enEdition === 'object' || (enEdition === 'nouvelle' && nouvelles.length < 2)">
        <summary class="min-h-11 py-2 font-medium">Lien avec le logiciel de réception</summary>
        <Champ nom="Référence externe" :erreur="champs.reference_externe" class="pt-2"><input v-model="c.reference_externe" class="saisie" maxlength="100" /></Champ>
      </details>
      <Bascule v-if="typeof enEdition === 'object'" v-model="c.archivee" nom="Archivée" aide="Retirée du programme ; son historique est conservé." />
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button v-if="enEdition === 'serie'" class="btn btn-principal w-full" :disabled="enCours || !!souci || (numeros.length > 0 && !aCreer.length)">
        {{ aCreer.length && !souci ? `Ajouter ${pluriel(aCreer.length, 'chambre')}` : 'Ajouter' }}
      </button>
      <button v-else class="btn btn-principal w-full" :disabled="enCours">Enregistrer</button>
    </form>
  </Feuille>
</template>
