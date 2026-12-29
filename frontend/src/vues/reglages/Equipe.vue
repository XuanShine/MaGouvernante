<script setup lang="ts">
import { ChevronRight, Plus } from 'lucide-vue-next'
import { reactive, ref } from 'vue'
import { api, obtenir } from '../../api/client'
import type { Membre, RoleMembre } from '../../api/types'
import Bascule from '../../composants/Bascule.vue'
import Champ from '../../composants/Champ.vue'
import EnTeteReglage from '../../composants/EnTeteReglage.vue'
import Feuille from '../../composants/Feuille.vue'
import { demander } from '../../composants/confirmation'
import { useEnvoi } from '../../composants/envoi'
import { useLecture } from '../../composants/lecture'
import { ROLES } from '../../domaine/libelles'
import { useAvis } from '../../stores/avis'
import { useSession } from '../../stores/session'

const CHOIX: RoleMembre[] = ['femme_de_menage', 'gouvernante', 'receptionniste', 'maintenance', 'admin']
const session = useSession()
const avis = useAvis()
const { enCours, message, champs, envoyer } = useEnvoi()
const { donnees, erreur, relire } = useLecture((hotel_id) =>
  obtenir(api.GET('/hotels/{hotel_id}/membres', { params: { path: { hotel_id } } })),
)

const enEdition = ref<Membre | 'nouveau' | null>(null)
const f = reactive({ identifiant: '', nom: '', email: '', role: 'femme_de_menage' as RoleMembre, mot_de_passe: '', actif: true })

function ouvrir(membre: Membre | null) {
  message.value = ''
  champs.value = {}
  enEdition.value = membre ?? 'nouveau'
  Object.assign(f, {
    identifiant: membre?.identifiant ?? '',
    nom: membre?.nom ?? '',
    email: membre?.email ?? '',
    role: membre?.role ?? 'femme_de_menage',
    mot_de_passe: '',
    actif: membre?.actif ?? true,
  })
}

async function enregistrer() {
  const membre = enEdition.value
  const hotel_id = session.hotel!.id
  const ok = await envoyer(async () => {
    if (membre === 'nouveau') {
      await obtenir(
        api.POST('/hotels/{hotel_id}/membres', {
          params: { path: { hotel_id } },
          body: {
            identifiant: f.identifiant.trim(),
            role: f.role,
            nom: f.nom.trim() || null,
            email: f.email.trim() || null,
            mot_de_passe: f.mot_de_passe || null,
          },
        }),
      )
    } else {
      const compte = membre!.compte_modifiable
        ? { nom: f.nom.trim(), email: f.email.trim() || null, ...(f.mot_de_passe && { mot_de_passe: f.mot_de_passe }) }
        : {}
      await obtenir(
        api.PATCH('/hotels/{hotel_id}/membres/{membre_id}', {
          params: { path: { hotel_id, membre_id: membre!.id } },
          body: { role: f.role, actif: f.actif, ...compte },
        }),
      )
    }
  })
  if (!ok) return
  enEdition.value = null
  avis.montrer('Enregistré')
  void relire()
}

async function deconnecter(membre: Membre) {
  const suite = await demander({
    titre: `Déconnecter ${membre.nom} partout ?`,
    texte: 'Utile si un téléphone est perdu. Le mot de passe reste valable : changez-le aussi au besoin.',
    oui: 'Déconnecter',
    danger: true,
  })
  if (suite === null) return
  const params = { path: { hotel_id: session.hotel!.id, membre_id: membre.id } }
  if (await envoyer(() => obtenir(api.DELETE('/hotels/{hotel_id}/membres/{membre_id}/sessions', { params })))) {
    avis.montrer('Appareils déconnectés')
  }
}
</script>

<template>
  <EnTeteReglage titre="Équipe">
    <button type="button" class="btn btn-principal" @click="ouvrir(null)"><Plus :size="19" />Ajouter</button>
  </EnTeteReglage>
  <p v-if="erreur" role="alert" class="mb-3 text-alerte">{{ erreur }}</p>
  <ul class="carte divide-y divide-trait">
    <li v-for="m in donnees" :key="m.id">
      <button type="button" class="flex min-h-16 w-full items-center gap-3 px-4 py-2 text-left hover:bg-marine-clair" @click="ouvrir(m)">
        <span class="flex-1" :class="!m.actif && 'text-discret'">
          <span class="block font-semibold">{{ m.nom }}</span>
          <span class="block text-sm text-discret">{{ ROLES[m.role] }} · {{ m.identifiant }}{{ m.actif ? '' : ' · désactivé' }}</span>
        </span>
        <ChevronRight :size="20" class="text-discret" aria-hidden="true" />
      </button>
    </li>
  </ul>

  <Feuille v-if="enEdition" :titre="enEdition === 'nouveau' ? 'Ajouter une personne' : enEdition.nom" @fermer="enEdition = null">
    <form class="space-y-4" autocomplete="off" @submit.prevent="enregistrer">
      <Champ v-if="enEdition === 'nouveau'" nom="Identifiant de connexion" :erreur="champs.identifiant" aide="Pour un compte qui existe déjà dans un autre hôtel, l'identifiant et le rôle suffisent.">
        <input v-model="f.identifiant" class="saisie" required minlength="2" maxlength="64" pattern="\s*\S+\s*" autocapitalize="none" autocomplete="off" />
      </Champ>
      <Champ nom="Rôle" :erreur="champs.role">
        <select v-model="f.role" class="saisie"><option v-for="r in CHOIX" :key="r" :value="r">{{ ROLES[r] }}</option></select>
      </Champ>
      <template v-if="enEdition === 'nouveau' || enEdition.compte_modifiable">
        <Champ nom="Nom affiché" :erreur="champs.nom"><input v-model="f.nom" class="saisie" maxlength="120" :required="enEdition !== 'nouveau'" autocomplete="off" /></Champ>
        <Champ nom="E-mail (facultatif)" :erreur="champs.email"><input v-model="f.email" type="email" class="saisie" maxlength="200" autocomplete="off" /></Champ>
        <Champ :nom="enEdition === 'nouveau' ? 'Mot de passe' : 'Nouveau mot de passe'" :aide="enEdition === 'nouveau' ? '8 caractères au moins' : 'Laisser vide pour ne pas le changer'" :erreur="champs.mot_de_passe">
          <input v-model="f.mot_de_passe" type="password" class="saisie" minlength="8" maxlength="200" autocomplete="new-password" />
        </Champ>
      </template>
      <p v-else class="rounded-lg bg-marine-clair p-3 text-sm">
        Ce compte sert aussi ailleurs : seule la personne peut changer son nom et son mot de passe, depuis « Mon compte ».
      </p>
      <template v-if="enEdition !== 'nouveau'">
        <Bascule v-model="f.actif" nom="Accès à cet hôtel" />
        <button v-if="enEdition.compte_modifiable" type="button" class="btn btn-danger w-full" @click="deconnecter(enEdition)">Déconnecter tous ses appareils</button>
      </template>
      <p v-if="message" role="alert" class="font-medium text-alerte">{{ message }}</p>
      <button class="btn btn-principal w-full" :disabled="enCours">Enregistrer</button>
    </form>
  </Feuille>
</template>
