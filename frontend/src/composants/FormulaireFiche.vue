<script setup lang="ts">
import { Plus, X } from 'lucide-vue-next'
import { computed, reactive, ref } from 'vue'
import { api, obtenir } from '../api/client'
import type { CategorieMenage, FicheModification } from '../api/types'
import { CATEGORIES } from '../domaine/libelles'
import { useAvis } from '../stores/avis'
import { type Ligne, useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'
import Bascule from './Bascule.vue'
import Champ from './Champ.vue'
import Feuille from './Feuille.vue'
import { useEnvoi } from './envoi'

const props = defineProps<{ ligne: Ligne }>()
const emit = defineEmits<{ fermer: [] }>()
const session = useSession()
const programme = useProgramme()
const { enCours, message, champs, envoyer } = useEnvoi()

const COULEURS = ['#17294d', '#8a5a00', '#1c7548', '#6d2e46', '#6a4a94', '#b3261e']
const { fiche } = props.ligne
const pilote = computed(() => session.hotel?.programme_pilote ?? false)
const f = reactive({
  categorie: fiche.categorie as CategorieMenage,
  depart_fait: fiche.depart_fait,
  arrivee_faite: fiche.arrivee_faite,
  heure_depart: fiche.heure_depart ?? '',
  heure_arrivee: fiche.heure_arrivee ?? '',
  adultes: fiche.adultes ?? ('' as number | ''),
  enfants: fiche.enfants ?? ('' as number | ''),
  nom_client: fiche.nom_client ?? '',
  consignes: fiche.consignes,
  prioritaire: fiche.prioritaire,
  etiquettes: [...fiche.etiquettes],
  affectee_a_id: fiche.affectee_a?.utilisateur_id ?? null,
})
const nouvelle = ref('')
const couleur = ref(COULEURS[0])

function ajouterEtiquette() {
  const nom = nouvelle.value.trim()
  if (!nom) return
  f.etiquettes.push({ nom, couleur: couleur.value })
  nouvelle.value = ''
}

async function enregistrer() {
  ajouterEtiquette()
  const corps: FicheModification = {
    ...f,
    heure_depart: f.heure_depart || null,
    heure_arrivee: f.heure_arrivee || null,
    adultes: f.adultes === '' ? null : f.adultes,
    enfants: f.enfants === '' ? null : f.enfants,
    nom_client: f.nom_client.trim() || null,
  }
  // Un programme piloté par la réception ne se corrige pas ici ; la répartition du travail, si.
  const envoyes = pilote.value ? { affectee_a_id: f.affectee_a_id } : corps
  const ok = await envoyer(async () => {
    const maj = await obtenir(
      api.PATCH('/hotels/{hotel_id}/programmes/{jour}/fiches/{chambre_id}', {
        params: { path: { hotel_id: session.hotel!.id, jour: fiche.jour, chambre_id: fiche.chambre_id } },
        body: envoyes,
      }),
    )
    programme.fusionner([maj])
  })
  if (ok) {
    useAvis().montrer('Programme enregistré')
    emit('fermer')
  }
}
</script>

<template>
  <Feuille :titre="`Programme, chambre ${ligne.chambre.nom}`" large @fermer="emit('fermer')">
    <form class="space-y-4" @submit.prevent="enregistrer">
      <Champ nom="Confiée à" :erreur="champs.affectee_a_id">
        <select v-model="f.affectee_a_id" class="saisie">
          <option :value="null">Personne</option>
          <option v-for="a in programme.programme?.affectables" :key="a.utilisateur_id" :value="a.utilisateur_id">{{ a.nom }}</option>
        </select>
      </Champ>
      <p v-if="pilote" class="rounded-lg bg-marine-clair p-3 text-sm">
        Le reste du programme vient du logiciel de réception et se modifie là-bas.
      </p>
      <fieldset :disabled="pilote" class="space-y-4">
        <Champ nom="Type de ménage">
          <select v-model="f.categorie" class="saisie">
            <option v-for="(nom, cle) in CATEGORIES" :key="cle" :value="cle">{{ nom }}</option>
          </select>
        </Champ>
        <div class="grid grid-cols-2 gap-3">
          <Champ nom="Heure de départ" :erreur="champs.heure_depart"><input v-model="f.heure_depart" type="time" class="saisie" /></Champ>
          <Champ nom="Heure d'arrivée" :erreur="champs.heure_arrivee"><input v-model="f.heure_arrivee" type="time" class="saisie" /></Champ>
          <Champ nom="Adultes"><input v-model.number="f.adultes" type="number" min="0" max="50" class="saisie" /></Champ>
          <Champ nom="Enfants"><input v-model.number="f.enfants" type="number" min="0" max="50" class="saisie" /></Champ>
        </div>
        <Bascule v-model="f.depart_fait" nom="Le client est parti" :disabled="pilote" />
        <Bascule v-model="f.arrivee_faite" nom="Le client est arrivé" :disabled="pilote" />
        <Bascule v-model="f.prioritaire" nom="Chambre prioritaire" :disabled="pilote" />
        <Champ v-if="session.peut('client.voir')" nom="Nom du client"><input v-model="f.nom_client" class="saisie" maxlength="200" autocomplete="off" /></Champ>
        <Champ nom="Consignes"><textarea v-model="f.consignes" class="saisie" rows="3" maxlength="2000" /></Champ>
        <div>
          <span class="mb-1 block text-sm font-medium">Étiquettes</span>
          <div v-if="f.etiquettes.length" class="mb-2 flex flex-wrap gap-2">
            <button v-for="(e, rang) in f.etiquettes" :key="rang" type="button" class="flex min-h-9 items-center gap-1 rounded-full px-3 text-sm font-semibold text-white" :style="{ background: e.couleur }" :aria-label="`Retirer ${e.nom}`" @click="f.etiquettes.splice(rang, 1)">
              {{ e.nom }}<X :size="15" />
            </button>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <input v-model="nouvelle" class="saisie flex-1 basis-40" maxlength="40" placeholder="VIP, lit bébé…" aria-label="Nouvelle étiquette" @keydown.enter.prevent="ajouterEtiquette" />
            <span class="flex gap-1.5" role="radiogroup" aria-label="Couleur de l'étiquette">
              <button v-for="(c, rang) in COULEURS" :key="c" type="button" role="radio" :aria-checked="c === couleur" :aria-label="`Couleur ${rang + 1}`" class="size-8 rounded-full border-2" :class="c === couleur ? 'border-laiton' : 'border-white'" :style="{ background: c }" @click="couleur = c" />
            </span>
            <button type="button" class="btn" :disabled="!nouvelle.trim()" @click="ajouterEtiquette"><Plus :size="18" />Ajouter</button>
          </div>
        </div>
      </fieldset>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal w-full" :disabled="enCours">Enregistrer</button>
    </form>
  </Feuille>
</template>
