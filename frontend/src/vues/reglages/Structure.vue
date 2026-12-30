<script setup lang="ts">
import { Pencil, Plus } from 'lucide-vue-next'
import { computed, reactive, ref } from 'vue'
import { api, obtenir } from '../../api/client'
import type { Chambre, ChambreCreation, Etage } from '../../api/types'
import Bascule from '../../composants/Bascule.vue'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import Feuille from '../../composants/Feuille.vue'
import GrilleChambres from '../../composants/GrilleChambres.vue'
import { demander } from '../../composants/confirmation'
import { useEnvoi } from '../../composants/envoi'
import { useLecture } from '../../composants/lecture'
import { ranger } from '../../domaine/rangement'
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
const enEdition = ref<Chambre | 'nouvelle' | null>(null)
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
function ouvrirChambre(chambre: Chambre | null, etage_id = chambre?.etage_id ?? 0) {
  message.value = ''
  champs.value = {}
  enEdition.value = chambre ?? 'nouvelle'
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

async function enregistrerChambre() {
  const chambre = enEdition.value
  const path = { hotel_id: session.hotel!.id }
  const commun: Omit<ChambreCreation, 'nom'> = {
    etage_id: c.etage_id,
    type: c.type.trim() || null,
    lits: c.lits.trim() || null,
    capacite: nombre(c.capacite),
    equipements: morceaux(c.equipements),
    notes: c.notes.trim(),
    duree_recouche_min: nombre(c.duree_recouche_min),
    duree_depart_min: nombre(c.duree_depart_min),
    reference_externe: c.reference_externe.trim() || null,
  }
  const ok = await envoyer(async () => {
    if (chambre !== 'nouvelle') {
      await obtenir(
        api.PATCH('/hotels/{hotel_id}/chambres/{chambre_id}', {
          params: { path: { ...path, chambre_id: chambre!.id } },
          body: { ...commun, nom: c.nom.trim(), archivee: c.archivee },
        }),
      )
      return
    }
    const noms = morceaux(c.nom)
    while (noms.length) {
      await obtenir(api.POST('/hotels/{hotel_id}/chambres', { params: { path }, body: { ...commun, nom: noms[0] } }))
      noms.shift()
      // En cas d'échec au milieu, seules les chambres restantes sont encore dans le champ.
      c.nom = noms.join(', ')
    }
  })
  void relire()
  if (!ok) return
  enEdition.value = null
  avis.montrer('Enregistré')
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
    <div class="mb-3 flex items-center gap-1">
      <h2 class="font-semibold">{{ e.libelle }}</h2>
      <button type="button" class="btn-icone" :aria-label="`Modifier ${e.libelle}`" @click="ouvrirEtage(e)"><Pencil :size="17" /></button>
      <span class="flex-1" />
      <button type="button" class="btn" @click="ouvrirChambre(null, e.id)"><Plus :size="18" />Chambres</button>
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

  <Feuille v-if="enEdition" :titre="enEdition === 'nouvelle' ? 'Nouvelles chambres' : `Chambre ${enEdition.nom}`" large @fermer="enEdition = null">
    <form class="space-y-4" @submit.prevent="enregistrerChambre">
      <Champ :nom="enEdition === 'nouvelle' ? 'Numéros' : 'Numéro ou nom'" :aide="enEdition === 'nouvelle' ? 'Plusieurs à la fois : 101, 102, 103' : undefined" :erreur="champs.nom">
        <input v-model="c.nom" class="saisie" required autocomplete="off" />
      </Champ>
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
      <details>
        <summary class="min-h-11 py-2 font-medium">Lien avec le logiciel de réception</summary>
        <Champ nom="Référence externe" :erreur="champs.reference_externe" class="pt-2"><input v-model="c.reference_externe" class="saisie" maxlength="100" /></Champ>
      </details>
      <Bascule v-if="enEdition !== 'nouvelle'" v-model="c.archivee" nom="Archivée" aide="Retirée du programme ; son historique est conservé." />
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal w-full" :disabled="enCours">Enregistrer</button>
    </form>
  </Feuille>
</template>
