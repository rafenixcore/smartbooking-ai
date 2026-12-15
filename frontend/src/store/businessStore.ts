/**
 * Business Store - Zustand state management for business context
 */
import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Business, BusinessFormData } from '@/types'
import { businessAPI } from '@/services/api'

interface BusinessState {
  currentBusiness: Business | null
  businesses: Business[]
  businessTotal: number
  businessOffset: number
  isLoading: boolean
  error: string | null

  // Actions
  fetchBusinesses: (offset?: number, q?: string) => Promise<void>
  createBusiness: (data: BusinessFormData) => Promise<Business>
  setCurrentBusiness: (business: Business) => void
  updateBusiness: (id: number, data: Partial<Business>, addressDecisions?: Record<number, string>) => Promise<void>
  clearError: () => void
}

export const useBusinessStore = create<BusinessState>()(
  persist(
    (set, get) => ({
      currentBusiness: null,
      businesses: [],
      businessTotal: 0,
      businessOffset: 0,
      isLoading: false,
      error: null,

      fetchBusinesses: async (offset = 0, q) => {
        set({ isLoading: true, error: null })
        try {
          const page = await businessAPI.list(offset, 50, q, true)
          const businesses = page.results
          const current = get().currentBusiness
          let currentStillExists = current
            ? businesses.some((business) => business.id === current.id && business.is_active)
            : false
          if (current && q) currentStillExists = true
          if (current && !currentStillExists && !q) {
            try {
              const selected = await businessAPI.get(current.id)
              currentStillExists = selected.is_active
              if (selected.is_active) set({ currentBusiness: selected })
            } catch {
              currentStillExists = false
            }
          }
          const firstActiveBusiness = businesses.find((business) => business.is_active) || null
          set({
            businesses,
            businessTotal: page.count,
            businessOffset: page.offset || 0,
            isLoading: false,
            currentBusiness: currentStillExists ? get().currentBusiness || current : firstActiveBusiness,
          })
        } catch (error: any) {
          set({
            error: error.response?.data?.detail || 'Error cargando negocios',
            isLoading: false,
          })
          throw error
        }
      },

      createBusiness: async (data: BusinessFormData) => {
        set({ isLoading: true, error: null })
        try {
          const created = await businessAPI.create(data)
          const businesses = [created, ...get().businesses.filter((business) => business.id !== created.id)].slice(0, 50)
          set({
            businesses,
            businessTotal: get().businessTotal + 1,
            businessOffset: 0,
            currentBusiness: created,
            isLoading: false,
          })
          return created
        } catch (error: any) {
          set({
            error: error.response?.data?.detail || error.message || 'Error creando negocio',
            isLoading: false,
          })
          throw error
        }
      },

      setCurrentBusiness: (business: Business) => {
        if (business.is_active) set({ currentBusiness: business })
      },

      updateBusiness: async (id: number, data: Partial<Business>, addressDecisions?: Record<number, string>) => {
        set({ isLoading: true, error: null })
        try {
          const updated = await businessAPI.update(id, data, addressDecisions)

          // Update in list
          const businesses = get().businesses.map((b) =>
            b.id === id ? updated : b
          )

          // Update current if it's the same
          const currentBusiness =
            get().currentBusiness?.id === id ? updated : get().currentBusiness

          set({
            businesses,
            currentBusiness,
            isLoading: false,
          })
        } catch (error: any) {
          set({
            error: error.response?.data?.detail || 'Error actualizando negocio',
            isLoading: false,
          })
          throw error
        }
      },

      clearError: () => set({ error: null }),
    }),
    {
      name: 'business-storage',
      partialize: (state) => ({
        currentBusiness: state.currentBusiness,
        businesses: state.businesses,
      }),
    }
  )
)
