import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { ApiError, api, setStoredBearerToken } from '../services/api'
import type { AuthMe, Hotel, HotelDisponible, RoleHotel, UserMe } from '../types/api'

const AUTH_SNAPSHOT_KEY = 'mg_auth_snapshot'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserMe | null>(null)
  const hotel = ref<Hotel | null>(null)
  const role = ref<RoleHotel | null>(null)
  const hotelsDisponibles = ref<HotelDisponible[]>([])
  const initialized = ref(false)
  const loading = ref(false)

  const isAuthenticated = computed(() => user.value !== null)
  const isManager = computed(() => role.value === 'admin' || role.value === 'gouvernante')
  const isAdmin = computed(() => role.value === 'admin' || Boolean(user.value?.est_super_admin))
  const isSuperAdmin = computed(() => Boolean(user.value?.est_super_admin))

  function applyAuthMe(data: AuthMe) {
    user.value = data.user
    hotel.value = data.hotel
    role.value = data.role
    hotelsDisponibles.value = data.hotels_disponibles
    if (data.token) {
      setStoredBearerToken(data.token)
    }
    const snapshot: AuthMe = { ...data, token: undefined }
    localStorage.setItem(AUTH_SNAPSHOT_KEY, JSON.stringify(snapshot))
  }

  function clearAuth() {
    user.value = null
    hotel.value = null
    role.value = null
    hotelsDisponibles.value = []
    setStoredBearerToken(null)
    localStorage.removeItem(AUTH_SNAPSHOT_KEY)
  }

  async function fetchMe(): Promise<void> {
    loading.value = true
    try {
      const data = await api.me()
      applyAuthMe(data)
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError) {
        const raw = localStorage.getItem(AUTH_SNAPSHOT_KEY)
        if (raw) {
          try {
            const snap = JSON.parse(raw) as AuthMe
            applyAuthMe(snap)
            return
          } catch {
            clearAuth()
          }
        }
      } else {
        clearAuth()
      }
    } finally {
      initialized.value = true
      loading.value = false
    }
  }

  async function login(identifiant: string, password: string): Promise<void> {
    loading.value = true
    try {
      const data = await api.login(identifiant, password)
      applyAuthMe(data)
      initialized.value = true
    } finally {
      loading.value = false
    }
  }

  async function switchHotel(hotelId: number): Promise<void> {
    const data = await api.switchHotel(hotelId)
    applyAuthMe(data)
  }

  async function refreshHotel(updated: Hotel) {
    hotel.value = updated
    const raw = localStorage.getItem(AUTH_SNAPSHOT_KEY)
    if (raw) {
      try {
        const snap = JSON.parse(raw) as AuthMe
        snap.hotel = updated
        localStorage.setItem(AUTH_SNAPSHOT_KEY, JSON.stringify(snap))
      } catch {
        // ignore
      }
    }
  }

  async function logout(): Promise<void> {
    try {
      await api.logout()
    } catch {
      // always clear locally even if offline
    }
    clearAuth()
  }

  return {
    user,
    hotel,
    role,
    hotelsDisponibles,
    initialized,
    loading,
    isAuthenticated,
    isManager,
    isAdmin,
    isSuperAdmin,
    fetchMe,
    login,
    switchHotel,
    refreshHotel,
    logout,
  }
})
