<script setup lang="ts">
import { Trash2 } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { api, obtenir } from '../api/client'
import { dateLongue } from '../domaine/dates'
import { modification, saisieDe } from '../domaine/preparation'
import { useAvis } from '../stores/avis'
import { type Ligne, useProgramme } from '../stores/programme'
import { useSession } from '../stores/session'
import ChampsFiche from './ChampsFiche.vue'
import Feuille from './Feuille.vue'
import { demander } from './confirmation'
import { useEnvoi } from './envoi'

const props = defineProps<{ ligne: Ligne; jour: string }>()
const emit = defineEmits<{ fermer: [] }>()
const session = useSession()
const programme = useProgramme()
const avis = useAvis()
const { enCours, message, envoyer } = useEnvoi()

// Figées à l'ouverture : on n'envoie que ce que la personne a changé depuis.
const { chambre, fiche } = props.ligne
const avant = saisieDe(fiche)
const saisie = ref({ ...avant })
const supprimable = computed(() => fiche && !fiche.menages.length && !fiche.verifications.length)
const params = { path: { hotel_id: session.hotel!.id, jour: props.jour, chambre_id: chambre.id } }
const adresse = '/hotels/{hotel_id}/programmes/{jour}/fiches/{chambre_id}'

async function enregistrer() {
  const body = modification(avant, saisie.value)
  if (!body) return emit('fermer')
  const ok = await envoyer(async () => programme.fusionner([await obtenir(api.PATCH(adresse, { params, body }))]))
  if (!ok) return
  avis.montrer(`Chambre ${chambre.nom} : fiche enregistrée`)
  emit('fermer')
}
async function supprimer() {
  const titre = `Supprimer la fiche de la chambre ${chambre.nom} ?`
  if ((await demander({ titre, texte: "Il n'y aura rien de prévu ce jour-là.", oui: 'Supprimer', danger: true })) === null) return
  const ok = await envoyer(async () => {
    await obtenir(api.DELETE(adresse, { params }))
    await programme.charger()
  })
  if (ok) emit('fermer')
}
</script>

<template>
  <Feuille :titre="`Chambre ${chambre.nom}, ${dateLongue(jour)}`" large @fermer="emit('fermer')">
    <form class="space-y-4" @submit.prevent="enregistrer">
      <ChampsFiche
        v-model="saisie"
        :chambre="chambre.nom"
        :fiche
        :affectables="session.peut('fiches.affecter') ? programme.programme?.affectables : undefined"
        tout-montrer
      />
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal w-full" :disabled="enCours || !saisie.type">Enregistrer</button>
      <button v-if="supprimable" type="button" class="btn btn-danger w-full" :disabled="enCours" @click="supprimer"><Trash2 :size="18" />Supprimer la fiche</button>
    </form>
  </Feuille>
</template>
