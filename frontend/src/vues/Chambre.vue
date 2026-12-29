<script setup lang="ts">
import { ArrowLeft, Clock, Flag, Pencil, Plus, UsersRound } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { api, messageDe, obtenir } from '../api/client'
import type { Evenement, Incident } from '../api/types'
import ActionsStatut from '../composants/ActionsStatut.vue'
import DetailIncident from '../composants/DetailIncident.vue'
import FormulaireFiche from '../composants/FormulaireFiche.vue'
import FormulaireIncident from '../composants/FormulaireIncident.vue'
import LigneIncident from '../composants/LigneIncident.vue'
import { demander } from '../composants/confirmation'
import { duree, heure, jourLisible, moment } from '../domaine/dates'
import { CATEGORIES, HORS_SERVICE, STATUTS, occupants, passage, raconter } from '../domaine/libelles'
import { minutesPrevues } from '../domaine/lignes'
import { useAvis } from '../stores/avis'
import { useFile } from '../stores/file'
import { useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'

const props = defineProps<{ id: number }>()
const session = useSession()
const programme = useProgramme()
const file = useFile()
const avis = useAvis()

const ligne = computed(() => programme.lignes.find((l) => l.chambre.id === props.id))
const apparence = computed(() => {
  if (!ligne.value) return HORS_SERVICE
  return ligne.value.chambre.hors_service ? HORS_SERVICE : STATUTS[ligne.value.fiche.statut]
})
const depuis = computed(() => {
  const instant = ligne.value?.chambre.hors_service
    ? ligne.value.chambre.hors_service_depuis
    : ligne.value?.fiche.statut_depuis
  return instant ? `depuis ${moment(instant, session.fuseau, programme.horloge)}` : ''
})

// ── Note de ménage ──
const note = ref<string | null>(null)
async function garderNote() {
  if (!ligne.value || note.value === null) return
  try {
    const { chambre, fiche } = ligne.value
    if (note.value.trim() !== fiche.note) {
      await file.faire(chambre, fiche.jour, { nature: 'note', note: note.value.trim() })
    }
    note.value = null
  } catch (erreur) {
    avis.erreur(erreur)
  }
}

// ── Incidents et historique : lus en ligne ──
const incidents = ref<Incident[]>([])
const historique = ref<Evenement[]>([])
const suivant = ref<number | null>(null)
const erreurDetails = ref('')
const parametres = () => ({ hotel_id: session.hotel!.id, chambre_id: props.id })

async function chargerDetails() {
  if (!session.hotel) return
  const { hotel_id, chambre_id } = parametres()
  try {
    const [i, h] = await Promise.all([
      obtenir(
        api.GET('/hotels/{hotel_id}/incidents', {
          params: { path: { hotel_id }, query: { chambre_id, statut: ['ouvert', 'en_cours'] } },
        }),
      ),
      obtenir(
        api.GET('/hotels/{hotel_id}/chambres/{chambre_id}/historique', {
          params: { path: { hotel_id, chambre_id }, query: { limite: 15 } },
        }),
      ),
    ])
    if (chambre_id !== props.id) return
    incidents.value = i.elements
    historique.value = h.elements
    suivant.value = h.suivant
    erreurDetails.value = ''
  } catch (erreur) {
    erreurDetails.value = messageDe(erreur)
  }
}
async function chargerSuite() {
  try {
    const { elements, suivant: apres } = await obtenir(
      api.GET('/hotels/{hotel_id}/chambres/{chambre_id}/historique', {
        params: { path: parametres(), query: { avant: suivant.value ?? undefined } },
      }),
    )
    historique.value.push(...elements)
    suivant.value = apres
  } catch (erreur) {
    avis.erreur(erreur)
  }
}
// Le programme est relu à chaque événement de l'hôtel : c'est aussi le bon moment pour l'historique.
watch([() => props.id, () => session.hotel?.id, () => programme.luLe, () => programme.versionIncidents], chargerDetails, {
  immediate: true,
})

// ── Encadrement ──
const edition = ref(false)
const signalement = ref(false)
const incidentOuvert = ref<Incident | null>(null)

async function changerService(horsService: boolean) {
  const nom = ligne.value!.chambre.nom
  const reponse = await demander(
    horsService
      ? { titre: `Mettre la chambre ${nom} hors service`, saisie: 'Motif (facultatif)', oui: 'Mettre hors service', danger: true }
      : { titre: `Remettre la chambre ${nom} en service ?`, texte: 'Elle reprend son statut de ménage.', oui: 'Remettre en service' },
  )
  if (reponse === null) return
  try {
    const params = { path: parametres() }
    const adresse = '/hotels/{hotel_id}/chambres/{chambre_id}/hors-service'
    await obtenir(horsService ? api.PUT(adresse, { params, body: { motif: reponse } }) : api.DELETE(adresse, { params }))
    await programme.charger()
  } catch (erreur) {
    avis.erreur(erreur)
  }
}
</script>

<template>
  <div class="mb-3 flex items-center gap-2">
    <RouterLink to="/" class="btn-icone -ml-2" aria-label="Retour au programme"><ArrowLeft /></RouterLink>
    <span class="flex-1 text-discret first-letter:uppercase">{{ jourLisible(programme.jour, programme.aujourdhui) }}</span>
    <button v-if="ligne && session.peut('programme.gerer')" type="button" class="btn" @click="edition = true"><Pencil :size="18" />Programme</button>
  </div>

  <p v-if="!ligne" class="py-16 text-center text-discret">
    {{ programme.programme ? "Cette chambre n'est plus dans cet hôtel." : programme.erreur || 'Chargement…' }}
  </p>

  <div v-else class="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-start">
    <div class="space-y-4">
      <section class="carte overflow-hidden">
        <div class="relative border-b border-trait px-5 pt-5 pb-4" :class="apparence.plein">
          <span class="absolute top-4 right-5 size-7 oeillet" aria-hidden="true" />
          <h1 class="font-porte text-7xl leading-none font-semibold"><span class="sr-only">Chambre </span>{{ ligne.chambre.nom }}</h1>
          <p class="mt-2 flex items-center gap-2 text-lg font-semibold" role="status">
            <component :is="apparence.icone" :size="22" aria-hidden="true" />{{ apparence.nom }}
            <span class="text-base font-normal">{{ depuis }}</span>
          </p>
          <p v-if="ligne.chambre.hors_service && ligne.chambre.hors_service_motif" class="mt-1">{{ ligne.chambre.hors_service_motif }}</p>
        </div>
        <div class="space-y-3 p-5">
          <p class="flex flex-wrap items-center gap-x-3 gap-y-1 text-lg">
            <strong class="font-semibold">{{ CATEGORIES[ligne.fiche.categorie] }}</strong>
            <span v-if="passage(ligne.fiche)">{{ passage(ligne.fiche) }}</span>
            <span v-if="ligne.fiche.prioritaire" class="flex items-center gap-1 font-semibold text-alerte"><Flag :size="18" class="fill-current" />Prioritaire</span>
          </p>
          <p v-if="occupants(ligne.fiche) || ligne.fiche.nom_client" class="flex items-center gap-2">
            <UsersRound :size="18" class="shrink-0 text-discret" aria-hidden="true" />
            {{ [ligne.fiche.nom_client, occupants(ligne.fiche)].filter(Boolean).join(' · ') }}
          </p>
          <p v-if="minutesPrevues(ligne.chambre, ligne.fiche) || ligne.fiche.debut_le" class="flex items-center gap-2">
            <Clock :size="18" class="shrink-0 text-discret" aria-hidden="true" />
            <span>
              <template v-if="ligne.fiche.debut_le">
                {{ heure(ligne.fiche.debut_le, session.fuseau) }}<template v-if="ligne.fiche.fin_le">–{{ heure(ligne.fiche.fin_le, session.fuseau) }}</template>
              </template>
              <template v-if="minutesPrevues(ligne.chambre, ligne.fiche)">{{ ligne.fiche.debut_le ? ' · ' : '' }}prévu {{ duree(minutesPrevues(ligne.chambre, ligne.fiche)) }}</template>
            </span>
          </p>
          <p v-if="ligne.fiche.etiquettes.length" class="flex flex-wrap gap-2">
            <span v-for="(e, rang) in ligne.fiche.etiquettes" :key="rang" class="rounded-full px-3 py-1 text-sm font-semibold text-white" :style="{ background: e.couleur }">{{ e.nom }}</span>
          </p>
          <p v-if="ligne.fiche.consignes" class="rounded-lg bg-en-cours-clair p-3 font-medium whitespace-pre-line">{{ ligne.fiche.consignes }}</p>
          <p class="text-discret">
            {{ ligne.fiche.affectee_a ? `Confiée à ${ligne.fiche.affectee_a.nom}` : 'Confiée à personne' }}
            <template v-if="ligne.fiche.controle_par && ligne.fiche.controle_le">
              · contrôlée par {{ ligne.fiche.controle_par.nom }} à {{ heure(ligne.fiche.controle_le, session.fuseau) }}
            </template>
          </p>
          <ActionsStatut :ligne />
        </div>
      </section>

      <section class="carte p-5">
        <h2 class="mb-2 font-semibold">Note de ménage</h2>
        <form v-if="note !== null" class="space-y-2" @submit.prevent="garderNote">
          <textarea v-model="note" class="saisie" rows="3" maxlength="2000" aria-label="Note de ménage" />
          <div class="flex justify-end gap-2">
            <button type="button" class="btn" @click="note = null">Annuler</button>
            <button class="btn btn-principal">Enregistrer</button>
          </div>
        </form>
        <template v-else>
          <p v-if="ligne.fiche.note" class="mb-2 whitespace-pre-line">{{ ligne.fiche.note }}</p>
          <button type="button" class="btn" @click="note = ligne.fiche.note"><Pencil :size="17" />{{ ligne.fiche.note ? 'Modifier' : 'Ajouter une note' }}</button>
        </template>
      </section>
    </div>

    <div class="space-y-4">
      <section class="carte p-5">
        <div class="mb-2 flex items-center gap-2">
          <h2 class="flex-1 font-semibold">Incidents en cours</h2>
          <button type="button" class="btn" @click="signalement = true"><Plus :size="18" />Signaler</button>
        </div>
        <p v-for="o in file.enAttente.filter((o) => o.nature === 'incident' && o.chambre_id === id)" :key="o.numero" class="carte mb-2 border-dashed p-3 text-discret">
          {{ o.nature === 'incident' ? o.corps.titre : '' }} — en attente d'envoi
        </p>
        <ul class="space-y-2">
          <li v-for="i in incidents" :key="i.id"><LigneIncident :incident="i" sans-emplacement @click="incidentOuvert = i" /></li>
        </ul>
        <p v-if="erreurDetails" class="text-discret">
          {{ ligne.fiche.incidents_ouverts ? `Incidents ouverts : ${ligne.fiche.incidents_ouverts}. ` : '' }}{{ erreurDetails }}
        </p>
        <p v-else-if="!ligne.fiche.incidents_ouverts" class="text-discret">Aucun incident ouvert.</p>
      </section>

      <section class="carte p-5">
        <h2 class="mb-2 font-semibold">La chambre</h2>
        <p>{{ [ligne.chambre.type, ligne.chambre.lits, ligne.chambre.capacite && `${ligne.chambre.capacite} personnes`].filter(Boolean).join(' · ') || 'Aucune description.' }}</p>
        <p v-if="ligne.chambre.equipements.length" class="mt-1 text-discret">{{ ligne.chambre.equipements.join(', ') }}</p>
        <p v-if="ligne.chambre.notes" class="mt-2 whitespace-pre-line">{{ ligne.chambre.notes }}</p>
        <button v-if="!ligne.chambre.hors_service && session.peut('chambres.bloquer')" type="button" class="btn btn-danger mt-3" @click="changerService(true)">Mettre hors service</button>
        <button v-if="ligne.chambre.hors_service && session.peut('chambres.debloquer')" type="button" class="btn mt-3" @click="changerService(false)">Remettre en service</button>
      </section>

      <section v-if="historique.length" class="carte p-5">
        <h2 class="mb-2 font-semibold">Historique</h2>
        <ol class="divide-y divide-trait">
          <li v-for="e in historique" :key="e.id" class="flex justify-between gap-3 py-2">
            <span class="min-w-0">
              {{ raconter(e) }}
              <span v-if="e.donnees.commentaire" class="block font-medium">« {{ e.donnees.commentaire }} »</span>
              <span class="block text-sm text-discret">{{ e.acteur.nom }}{{ e.donnees.via_pastille ? ' · pastille scannée' : '' }}</span>
            </span>
            <time class="shrink-0 text-sm text-discret" :datetime="e.effectue_le">{{ moment(e.effectue_le, session.fuseau, programme.horloge) }}</time>
          </li>
        </ol>
        <button v-if="suivant" type="button" class="btn mt-3 w-full" @click="chargerSuite">Voir la suite</button>
      </section>
    </div>
  </div>

  <FormulaireFiche v-if="edition && ligne" :ligne @fermer="edition = false" />
  <FormulaireIncident v-if="signalement" :chambre-id="id" @fermer="signalement = false" />
  <DetailIncident v-if="incidentOuvert" :key="incidentOuvert.id" :incident="incidentOuvert" @fermer="incidentOuvert = null" @change="(i) => ((incidentOuvert = i), chargerDetails())" />
</template>
