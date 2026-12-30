import { createRouter, createWebHistory } from 'vue-router'
import type { Permission } from './api/types'
import { useSession } from './stores/session'
import VueChambre from './vues/Chambre.vue'
import VueConnexion from './vues/Connexion.vue'
import VueProgramme from './vues/Programme.vue'
import VueSignalements from './vues/Signalements.vue'

declare module 'vue-router' {
  interface RouteMeta {
    titre: string
    publique?: boolean
    permission?: Permission
    /** Seuls écrans du super-administrateur, avec ceux qui sont `horsHotel`. */
    superAdmin?: boolean
    /** Ne montre rien d'un hôtel. */
    horsHotel?: boolean
  }
}

export const routeur = createRouter({
  history: createWebHistory(),
  scrollBehavior: (_vers, _de, position) => position ?? { top: 0 },
  routes: [
    { path: '/', component: VueProgramme, meta: { titre: 'Programme' } },
    { path: '/chambres/:id(\\d+)', component: VueChambre, props: (r) => ({ id: Number(r.params.id) }), meta: { titre: 'Chambre' } },
    {
      path: '/preparer',
      component: () => import('./vues/Preparer.vue'),
      meta: { titre: 'Préparer la journée', permission: 'fiches.gerer' },
    },
    { path: '/signalements', component: VueSignalements, meta: { titre: 'Signalements' } },
    { path: '/connexion', component: VueConnexion, meta: { titre: 'Connexion', publique: true } },
    { path: '/hotels', component: () => import('./vues/Hotels.vue'), meta: { titre: 'Hôtels', superAdmin: true } },
    {
      path: '/administrateurs',
      component: () => import('./vues/Administrateurs.vue'),
      meta: { titre: 'Administrateurs', superAdmin: true },
    },
    {
      path: '/reglages',
      component: () => import('./vues/reglages/Accueil.vue'),
      meta: { titre: 'Réglages', horsHotel: true },
    },
    {
      path: '/reglages/chambres',
      component: () => import('./vues/reglages/Structure.vue'),
      meta: { titre: 'Chambres et étages', permission: 'structure.gerer' },
    },
    {
      path: '/reglages/equipe',
      component: () => import('./vues/reglages/Equipe.vue'),
      meta: { titre: 'Équipe', permission: 'equipe.gerer' },
    },
    {
      path: '/reglages/hotel',
      component: () => import('./vues/reglages/Hotel.vue'),
      meta: { titre: 'Hôtel', permission: 'hotel.configurer' },
    },
    {
      path: '/reglages/roles',
      component: () => import('./vues/reglages/Roles.vue'),
      meta: { titre: 'Rôles', permission: 'roles.configurer' },
    },
    {
      path: '/reglages/cles-api',
      component: () => import('./vues/reglages/ClesApi.vue'),
      meta: { titre: 'Clés API', permission: 'cles_api.gerer' },
    },
    {
      path: '/reglages/compte',
      component: () => import('./vues/reglages/Compte.vue'),
      meta: { titre: 'Mon compte', horsHotel: true },
    },
    { path: '/:reste(.*)*', redirect: '/' },
  ],
})

routeur.beforeEach((vers) => {
  const session = useSession()
  if (!session.compte) return vers.meta.publique || { path: '/connexion', query: { suite: vers.fullPath } }
  if (vers.meta.publique) return '/'
  if (session.doitPointer) return vers.path === '/reglages' || '/reglages'
  if (vers.meta.permission && !session.peut(vers.meta.permission)) return '/reglages'
  if (session.compte.super_admin) return !!(vers.meta.superAdmin || vers.meta.horsHotel) || '/hotels'
  if (vers.meta.superAdmin) return '/reglages'
})

routeur.afterEach((vers) => {
  document.title = `${vers.meta.titre} · MaGouvernante`
})
