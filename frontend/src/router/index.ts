import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('../views/LoginView.vue'),
      meta: { public: true },
    },
    {
      path: '/',
      name: 'dashboard',
      component: () => import('../views/DashboardView.vue'),
    },
    {
      path: '/chambre/:id',
      name: 'room-detail',
      component: () => import('../views/RoomDetailView.vue'),
    },
    {
      path: '/t/:token',
      name: 'nfc-scan',
      component: () => import('../views/NfcScanView.vue'),
    },
    {
      path: '/incidents',
      name: 'incidents',
      component: () => import('../views/IncidentsView.vue'),
    },
    {
      path: '/admin/structure',
      name: 'admin-structure',
      component: () => import('../views/AdminStructureView.vue'),
      meta: { requiresManager: true },
    },
    {
      path: '/admin/nfc',
      name: 'admin-nfc',
      component: () => import('../views/AdminNfcView.vue'),
      meta: { requiresManager: true },
    },
    {
      path: '/admin/equipe',
      name: 'admin-equipe',
      component: () => import('../views/AdminEquipeView.vue'),
      meta: { requiresManager: true },
    },
    {
      path: '/admin/parametres',
      name: 'admin-parametres',
      component: () => import('../views/AdminParametresView.vue'),
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.initialized) {
    await auth.fetchMe()
  }

  if (to.meta.public) {
    if (auth.isAuthenticated && to.name === 'login') {
      const redirect = typeof to.query.redirect === 'string' ? to.query.redirect : '/'
      return redirect
    }
    return true
  }

  if (!auth.isAuthenticated) {
    return {
      name: 'login',
      query: { redirect: to.fullPath },
    }
  }

  if (to.meta.requiresManager && !auth.isManager && !auth.isSuperAdmin) {
    return { name: 'dashboard' }
  }

  return true
})

export default router
