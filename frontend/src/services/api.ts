/**
 * API Client - Axios configuration and API calls
 */
import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios'
import { toast } from 'sonner'
import type {
  LoginCredentials,
  LoginResponse,
  Business,
  BusinessFormData,
  BusinessReadiness,
  Service,
  ServiceFormData,
  Customer,
  CustomerFormData,
  Appointment,
  AppointmentFormData,
  ScheduleRule,
  ScheduleFormData,
  ScheduleException,
  ScheduleExceptionFormData,
  AvailabilityResponse,
  AvailabilityParams,
  WaitlistEntry,
  DashboardMetrics,
  OwnerTelegramActivation,
  PaginatedResponse,
  TelegramActivation,
  TimeBlock,
  TimeBlockFormData,
  OwnerInvitationPreview,
} from '@/types'
import type {
  PlatformAdmin,
  PlatformBusiness,
  PlatformInvitation,
  PlatformBusinessPage,
  PlatformWhatsAppConfig,
  PlatformInvitationPage,
  AdminAuditPage,
  PlatformMetricsResponse,
} from '@/types/platform'

const API_BASE_URL =
  (import.meta.env?.VITE_API_URL as string | undefined) ||
  (import.meta.env?.VITE_API_BASE_URL as string | undefined) ||
  '/api'

/** Cliente sin interceptores (refresh token) */
const apiPublic = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

const platformApi = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
})

platformApi.interceptors.request.use((config) => {
  const token = localStorage.getItem('platform_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

platformApi.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const request = error.config as InternalAxiosRequestConfig & { _platformRetry?: boolean }
    if (error.response?.status === 401 && request && !request._platformRetry) {
      request._platformRetry = true
      const refresh = localStorage.getItem('platform_refresh_token')
      if (refresh) {
        try {
          const { data } = await apiPublic.post<{ access_token: string; refresh: string }>(
            '/platform/auth/refresh', { refresh }
          )
          localStorage.setItem('platform_access_token', data.access_token)
          localStorage.setItem('platform_refresh_token', data.refresh)
          request.headers.Authorization = `Bearer ${data.access_token}`
          return platformApi(request)
        } catch {
          // La tienda de plataforma restablecerá el estado al recibir el 401.
        }
      }
      localStorage.removeItem('platform_access_token')
      localStorage.removeItem('platform_refresh_token')
    }
    return Promise.reject(error)
  }
)

type RawBusiness = {
  id: number
  owner_id?: number
  name: string
  phone_number?: string
  category?: string | null
  description?: string | null
  address?: string | null
  latitude?: number | null
  longitude?: number | null
  timezone?: string | null
  min_booking_notice_minutes?: number | null
  max_booking_advance_days?: number | null
  appointment_start_increment_minutes?: number | null
  config_json?: Record<string, unknown> | null
  is_active?: boolean
  daily_notification_enabled?: boolean
  onboarding_completed_at?: string | null
  created_at?: string
}

type RawService = {
  id: number
  business_id: number
  name: string
  description?: string | null
  duration_minutes: number
  buffer_minutes?: number
  price: number | string
  is_active?: boolean
  buffer_configured?: boolean
}

type RawCustomer = {
  id: number
  business_id: number
  name?: string | null
  phone_number: string
  is_active?: boolean
}

type RawPage<T> = { items: T[]; total: number; offset: number; limit: number }

type RawAppointment = {
  id: number
  business_id: number
  customer_id: number
  service_id: number
  date: string
  status: string
  reminder_24h_sent: boolean
  reminder_2h_sent: boolean
  created_at: string
  service_name_snapshot?: string | null
  duration_minutes_snapshot?: number | null
  buffer_minutes_snapshot?: number | null
  price_snapshot?: number | null
  terms_source?: string
  location_address_snapshot?: string | null
  location_source?: string
  operational_interval_confirmed?: boolean
  customer?: { id: number; name?: string | null; phone?: string | null } | null
  service?: { id: number; name?: string | null; duration_minutes?: number | null; price?: number | string | null } | null
}

type RawScheduleException = {
  id: number
  business_id: number
  date: string
  type: 'block' | 'open'
  all_day: boolean
  start_time?: string | null
  end_time?: string | null
  reason?: string | null
  created_at: string
  updated_at: string
  deleted_at?: string | null
  deleted_by?: number | null
  resolution_json?: { appointments?: Array<Record<string, unknown>> } | null
}

const nowIso = () => new Date().toISOString()

const statusFromApi = (status: string): Appointment['status'] => {
  const map: Record<string, Appointment['status']> = {
    P: 'pending',
    C: 'confirmed',
    A: 'cancelled',
    D: 'completed',
    pending: 'pending',
    confirmed: 'confirmed',
    cancelled: 'cancelled',
    canceled: 'cancelled',
    completed: 'completed',
  }
  return map[status] || 'unknown'
}

const statusToApi = (status: string): string => {
  const map: Record<string, string> = {
    pending: 'P',
    confirmed: 'C',
    cancelled: 'A',
    canceled: 'A',
    completed: 'D',
  }
  return map[status] || status
}

const mapBusiness = (raw: RawBusiness): Business => ({
  id: raw.id,
  owner: raw.owner_id || 0,
  name: raw.name,
  category: raw.category ?? undefined,
  description: raw.description || undefined,
  phone: raw.phone_number || '',
  email: undefined,
  address: raw.address || undefined,
  latitude: raw.latitude || undefined,
  longitude: raw.longitude || undefined,
  timezone: raw.timezone || 'America/Santo_Domingo',
  min_booking_notice_minutes: raw.min_booking_notice_minutes ?? null,
  max_booking_advance_days: raw.max_booking_advance_days ?? null,
  appointment_start_increment_minutes: raw.appointment_start_increment_minutes ?? 15,
  config_json: raw.config_json || undefined,
  is_active: raw.is_active ?? true,
  daily_notification_enabled: raw.daily_notification_enabled ?? true,
  onboarding_completed_at: raw.onboarding_completed_at ?? null,
  created_at: raw.created_at || nowIso(),
  updated_at: raw.created_at || nowIso(),
})

const mapService = (raw: RawService): Service => ({
  id: raw.id,
  business: raw.business_id,
  business_name: undefined,
  name: raw.name,
  description: raw.description || undefined,
  duration_minutes: raw.duration_minutes,
  buffer_minutes: raw.buffer_minutes ?? 0,
  buffer_configured: raw.buffer_configured ?? false,
  price: String(raw.price ?? 0),
  is_active: raw.is_active ?? true,
  created_at: nowIso(),
  updated_at: nowIso(),
})

const mapCustomer = (raw: RawCustomer): Customer => ({
  id: raw.id,
  business: raw.business_id,
  business_name: undefined,
  name: raw.name || 'Cliente',
  phone: raw.phone_number,
  email: undefined,
  notes: undefined,
  is_active: raw.is_active ?? true,
  created_at: nowIso(),
  updated_at: nowIso(),
})

const mapAppointment = (
  raw: RawAppointment,
  customerById: Map<number, Customer> = new Map(),
  serviceById: Map<number, Service> = new Map()
): Appointment => {
  const customer = customerById.get(raw.customer_id)
  const service = serviceById.get(raw.service_id)
  const termsVerified = raw.terms_source === 'new_agreed' || raw.terms_source === 'legacy_verified'

  return {
    id: raw.id,
    business: raw.business_id,
    business_name: undefined,
    customer: {
      id: raw.customer_id,
      name: raw.customer?.name || customer?.name || ('Cliente #' + raw.customer_id),
      phone: raw.customer?.phone || customer?.phone || '',
    },
    service: {
      id: raw.service_id,
      name: raw.service_name_snapshot || raw.service?.name || (termsVerified ? service?.name || 'Servicio no identificado' : 'Términos del servicio no comprobados'),
      duration_minutes: raw.duration_minutes_snapshot ?? raw.service?.duration_minutes ?? (termsVerified ? service?.duration_minutes ?? 0 : 0),
      price: raw.price_snapshot !== undefined && raw.price_snapshot !== null
        ? String(raw.price_snapshot)
        : (raw.service?.price != null ? String(raw.service.price) : (termsVerified ? service?.price || '0' : '0')),
    },
    scheduled_at: raw.date,
    status: statusFromApi(raw.status),
    cancellation_notes: undefined,
    reminder_24h_sent: raw.reminder_24h_sent,
    reminder_2h_sent: raw.reminder_2h_sent,
    created_at: raw.created_at,
    updated_at: raw.created_at,
    terms_source: raw.terms_source || 'legacy_unknown',
    buffer_minutes_snapshot: raw.buffer_minutes_snapshot ?? undefined,
    location_address_snapshot: raw.location_address_snapshot ?? undefined,
    location_source: raw.location_source || 'legacy_unknown',
    operational_interval_confirmed: raw.operational_interval_confirmed ?? false,
  }
}

const mapScheduleException = (raw: RawScheduleException): ScheduleException => ({
  id: raw.id,
  business_id: raw.business_id,
  date: raw.date,
  type: raw.type,
  all_day: raw.all_day,
  start_time: raw.start_time ?? null,
  end_time: raw.end_time ?? null,
  reason: raw.reason ?? null,
  created_at: raw.created_at,
  updated_at: raw.updated_at,
  deleted_at: raw.deleted_at ?? null,
  deleted_by: raw.deleted_by ?? null,
  resolution_json: raw.resolution_json ?? null,
})

api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = localStorage.getItem('access_token')
    if (token && config.headers) {
      config.headers.Authorization = 'Bearer ' + token
    }
    return config
  },
  (error) => Promise.reject(error)
)

function isAuthPath(url: string | undefined): boolean {
  if (!url) return false
  return (
    url.includes('/auth/token') ||
    url.includes('/auth/refresh') ||
    url.includes('/auth/verify-email') ||
    url.includes('/auth/password-reset/') ||
    url.includes('/auth/logout')
  )
}

function getApiErrorMessage(error: AxiosError): string | null {
  if (!error.response) {
    return 'No se pudo conectar con el servidor. Revisa tu conexión.'
  }

  const data = error.response.data as { detail?: unknown; message?: unknown } | undefined
  const detail = data?.detail || data?.message
  if (typeof detail === 'string') {
    return detail
  }

  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: unknown } | undefined
    if (typeof first?.msg === 'string') {
      return first.msg
    }
  }

  const statusMessages: Record<number, string> = {
    400: 'La información enviada no es válida.',
    403: 'No tienes permiso para realizar esta acción.',
    404: 'No se encontró el recurso solicitado.',
    409: 'La operación entra en conflicto con información existente.',
    422: 'Revisa los campos del formulario.',
  }

  if (error.response.status >= 500) {
    return 'Error en el servidor. Por favor, intenta más tarde.'
  }

  return statusMessages[error.response.status] || null
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean
    }
    const reqUrl = String(originalRequest?.url || '')

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !isAuthPath(reqUrl)
    ) {
      originalRequest._retry = true
      const refresh = localStorage.getItem('refresh_token')
      if (refresh) {
        try {
          const { data } = await apiPublic.post<{
            access_token: string
            refresh?: string
          }>('/auth/refresh', {
            refresh,
          })
          localStorage.setItem('access_token', data.access_token)
          if (data.refresh) {
            localStorage.setItem('refresh_token', data.refresh)
          }
          if (originalRequest.headers) {
            originalRequest.headers.Authorization = 'Bearer ' + data.access_token
          }
          return api(originalRequest)
        } catch {
          /* cae al logout */
        }
      }
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      window.location.href = '/login'
    }

    const message = getApiErrorMessage(error)
    if (message && !isAuthPath(reqUrl)) {
      toast.error(message)
    }

    return Promise.reject(error)
  }
)

function mapOwnerToUser(raw: Record<string, unknown>): LoginResponse['user'] {
  return {
    id: String(raw.id),
    email: String(raw.email),
    name: String(raw.name ?? ''),
    role: 'owner',
    email_verified: raw.email_verified === true,
    created_at: raw.created_at ? String(raw.created_at) : undefined,
  }
}

export const authAPI = {
  requestPasswordReset: async (email: string): Promise<void> => {
    await apiPublic.post('/auth/password-reset/request', { email })
  },

  confirmPasswordReset: async (token: string, password: string): Promise<void> => {
    await apiPublic.post('/auth/password-reset/confirm', { token, password })
  },

  verifyEmail: async (token: string): Promise<void> => {
    await api.post('/auth/verify-email', { token })
  },

  resendVerification: async (email: string): Promise<void> => {
    await apiPublic.post('/auth/resend-verification', { email })
  },

  getInvitation: async (token: string): Promise<OwnerInvitationPreview> => {
    const response = await apiPublic.post<OwnerInvitationPreview>(
      '/auth/invitations/preview',
      { token }
    )
    return response.data
  },

  acceptInvitation: async (token: string, password: string): Promise<void> => {
    await apiPublic.post('/auth/invitations/accept', { token, password })
  },

  login: async (credentials: LoginCredentials): Promise<LoginResponse> => {
    const params = new URLSearchParams()
    params.append('username', credentials.email)
    params.append('password', credentials.password)

    const response = await api.post<any>('/auth/token', params, {
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
    })

    return {
      access: response.data.access_token,
      refresh: response.data.refresh,
      user: mapOwnerToUser(response.data.user as Record<string, unknown>),
    }
  },

  logout: async (): Promise<void> => {
    try {
      await api.post('/auth/logout')
    } catch {
      /* sesión ya inválida */
    } finally {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
    }
  },

  refreshToken: async (refresh: string): Promise<{ access: string; refresh?: string }> => {
    const { data } = await apiPublic.post<{
      access_token: string
      refresh: string
    }>('/auth/refresh', {
      refresh,
    })
    return { access: data.access_token, refresh: data.refresh }
  },
}

export const platformAPI = {
  login: async (email: string, password: string): Promise<{
    access_token: string
    refresh: string
    admin: PlatformAdmin
  }> => {
    const form = new URLSearchParams()
    form.set('username', email)
    form.set('password', password)
    const { data } = await apiPublic.post('/platform/auth/token', form, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
    return data
  },

  me: async (): Promise<PlatformAdmin> => {
    const { data } = await platformApi.get<PlatformAdmin>('/platform/auth/me')
    return data
  },

  logout: async (): Promise<void> => {
    try {
      await platformApi.post('/platform/auth/logout')
    } finally {
      localStorage.removeItem('platform_access_token')
      localStorage.removeItem('platform_refresh_token')
    }
  },

  listBusinesses: async (params: {
    offset?: number
    limit?: number
    status?: 'active' | 'suspended'
    q?: string
  } = {}): Promise<PlatformBusinessPage> => {
    const { data } = await platformApi.get<PlatformBusinessPage>('/platform/businesses', { params })
    return data
  },

  getBusiness: async (businessId: number): Promise<PlatformBusiness> => {
    const { data } = await platformApi.get<PlatformBusiness>(`/platform/businesses/${businessId}`)
    return data
  },

  getWhatsAppConfig: async (businessId: number): Promise<PlatformWhatsAppConfig> => {
    const { data } = await platformApi.get<PlatformWhatsAppConfig>(
      `/platform/businesses/${businessId}/whatsapp`
    )
    return data
  },

  updateWhatsAppConfig: async (
    businessId: number,
    config: Pick<PlatformWhatsAppConfig, 'whatsapp_phone_number_id' | 'waba_id'>
  ): Promise<PlatformWhatsAppConfig> => {
    const { data } = await platformApi.put<PlatformWhatsAppConfig>(
      `/platform/businesses/${businessId}/whatsapp`, config
    )
    return data
  },

  setBusinessActive: async (businessId: number, active: boolean): Promise<PlatformBusiness> => {
    const action = active ? 'reactivate' : 'suspend'
    const { data } = await platformApi.post<PlatformBusiness>(
      `/platform/businesses/${businessId}/${action}`
    )
    return data
  },

  listInvitations: async (params: {
    offset?: number
    limit?: number
    status?: PlatformInvitation['status']
  } = {}): Promise<PlatformInvitationPage> => {
    const { data } = await platformApi.get<PlatformInvitationPage>('/platform/invitations', { params })
    return data
  },

  createInvitation: async (email: string): Promise<PlatformInvitation> => {
    const { data } = await platformApi.post<PlatformInvitation>('/platform/invitations', { email })
    return data
  },

  resendInvitation: async (invitationId: number): Promise<PlatformInvitation> => {
    const { data } = await platformApi.post<PlatformInvitation>(
      `/platform/invitations/${invitationId}/resend`
    )
    return data
  },

  revokeInvitation: async (invitationId: number): Promise<PlatformInvitation> => {
    const { data } = await platformApi.post<PlatformInvitation>(
      `/platform/invitations/${invitationId}/revoke`
    )
    return data
  },

  listAudit: async (params: {
    offset?: number
    limit?: number
    entity_type?: string
    entity_id?: string
  } = {}): Promise<AdminAuditPage> => {
    const { data } = await platformApi.get<AdminAuditPage>('/platform/audit', { params })
    return data
  },

  getMetrics: async (params: {
    from: string
    to: string
    offset?: number
    limit?: number
  }): Promise<PlatformMetricsResponse> => {
    const { data } = await platformApi.get<PlatformMetricsResponse>('/platform/metrics', { params })
    return data
  },
}

export const businessAPI = {
  list: async (offset = 0, limit = 50, q?: string, isActive?: boolean) => {
    const response = await api.get<RawPage<RawBusiness>>('/businesses/', { params: { offset, limit, q, is_active: isActive } })
    return {
      results: response.data.items.map(mapBusiness),
      count: response.data.total,
      offset: response.data.offset,
      limit: response.data.limit,
      next: response.data.offset + response.data.items.length < response.data.total ? String(response.data.offset + response.data.limit) : null,
      previous: response.data.offset > 0 ? String(Math.max(0, response.data.offset - response.data.limit)) : null,
    }
  },

  create: async (data: BusinessFormData): Promise<Business> => {
    const response = await api.post<RawBusiness>('/businesses/', {
      name: data.name,
      phone_number: data.phone,
      description: data.description || undefined,
      address: data.address || undefined,
    })
    return mapBusiness(response.data)
  },

  get: async (id: number): Promise<Business> => {
    const response = await api.get<RawBusiness>('/businesses/' + id)
    return mapBusiness(response.data)
  },

  readiness: async (id: number): Promise<BusinessReadiness> => {
    const response = await api.get<BusinessReadiness>('/businesses/' + id + '/readiness')
    return response.data
  },

  update: async (id: number, data: Partial<Business>, addressDecisions?: Record<number, string>): Promise<Business> => {
    const payload: Record<string, unknown> = { ...data }
    if (addressDecisions) payload.address_appointment_decisions = addressDecisions
    delete payload.category
    if ('phone' in payload) {
      payload.phone_number = payload.phone
      delete payload.phone
    }
    if ('owner' in payload) {
      payload.owner_id = payload.owner
      delete payload.owner
    }

    const response = await api.patch<RawBusiness>('/businesses/' + id, payload)
    return mapBusiness(response.data)
  },
}

export const ownerTravelAPI = {
  get: async (): Promise<{ travel_minutes: number | null }> => {
    const response = await api.get<{ travel_minutes: number | null }>('/businesses/owner/travel-margin')
    return response.data
  },
  update: async (travel_minutes: number | null): Promise<{ travel_minutes: number | null }> => {
    const response = await api.patch<{ travel_minutes: number | null }>(
      '/businesses/owner/travel-margin',
      { travel_minutes },
    )
    return response.data
  },
}

export const servicesAPI = {
  list: async (businessId?: number): Promise<Service[]> => {
    if (!businessId) return []
    const response = await api.get<RawService[]>('/businesses/' + businessId + '/services')
    return response.data.map(mapService)
  },

  get: async (id: number, businessId?: number): Promise<Service> => {
    if (!businessId) throw new Error('businessId is required')
    const response = await api.get<RawService>(
      '/businesses/' + businessId + '/services/' + id
    )
    return mapService(response.data)
  },

  create: async (data: ServiceFormData & { business: number }): Promise<Service> => {
    const response = await api.post<RawService>(
      '/businesses/' + data.business + '/services',
      {
        name: data.name,
        description: data.description,
        duration_minutes: Number(data.duration_minutes),
        buffer_minutes: Number(data.buffer_minutes ?? 0),
        price: Number(data.price),
        is_active: data.is_active,
      }
    )
    return mapService(response.data)
  },

  update: async (
    id: number,
    data: Partial<ServiceFormData>,
    businessId?: number
  ): Promise<Service> => {
    if (!businessId) throw new Error('businessId is required')
    const response = await api.patch<RawService>(
      '/businesses/' + businessId + '/services/' + id,
      {
        ...data,
        duration_minutes: data.duration_minutes !== undefined ? Number(data.duration_minutes) : undefined,
        buffer_minutes: data.buffer_minutes !== undefined ? Number(data.buffer_minutes) : undefined,
        price: data.price !== undefined ? Number(data.price) : undefined,
      }
    )
    return mapService(response.data)
  },

  delete: async (id: number, businessId?: number): Promise<void> => {
    if (!businessId) throw new Error('businessId is required')
    await api.delete('/businesses/' + businessId + '/services/' + id)
  },
}

export const customersAPI = {
  list: async (
    businessId?: number,
    offset = 0,
    limit = 50,
    q?: string,
    isActive?: boolean,
  ): Promise<PaginatedResponse<Customer>> => {
    if (!businessId) {
      return {
        count: 0,
        next: null,
        previous: null,
        results: [],
        offset,
        limit,
      }
    }

    const response = await api.get<RawPage<RawCustomer>>('/businesses/' + businessId + '/customers', {
      params: { offset, limit, q, is_active: isActive },
    })
    const results = response.data.items.map(mapCustomer)

    return {
      count: response.data.total,
      next: offset + results.length < response.data.total ? String(offset + limit) : null,
      previous: offset > 0 ? String(Math.max(0, offset - limit)) : null,
      results,
      offset: response.data.offset,
      limit: response.data.limit,
    }
  },

  get: async (id: number, businessId?: number): Promise<Customer> => {
    if (!businessId) throw new Error('businessId is required')
    const response = await api.get<RawCustomer>(
      '/businesses/' + businessId + '/customers/' + id
    )
    return mapCustomer(response.data)
  },

  create: async (data: CustomerFormData & { business: number }): Promise<Customer> => {
    const response = await api.post<RawCustomer>(
      '/businesses/' + data.business + '/customers',
      {
        name: data.name,
        phone_number: data.phone,
      }
    )
    return mapCustomer(response.data)
  },

  update: async (
    id: number,
    data: Partial<CustomerFormData>,
    businessId?: number
  ): Promise<Customer> => {
    if (!businessId) throw new Error('businessId is required')
    const response = await api.patch<RawCustomer>(
      '/businesses/' + businessId + '/customers/' + id,
      {
        name: data.name,
        phone_number: data.phone,
        ...(data.is_active !== undefined ? { is_active: data.is_active } : {}),
      }
    )
    return mapCustomer(response.data)
  },

  merge: async (
    businessId: number,
    payload: {
      primary_customer_id: number
      duplicate_customer_ids: number[]
      primary_name?: string
    }
  ): Promise<{ appointments_moved: number; waitlist_entries_moved: number }> => {
    const response = await api.post(
      `/businesses/${businessId}/customers/merge`,
      payload
    )
    return response.data
  },

  delete: async (id: number, businessId?: number): Promise<void> => {
    if (!businessId) throw new Error('businessId is required')
    await api.delete('/businesses/' + businessId + '/customers/' + id)
  },

  getAppointments: async (_customerId: number, _upcoming = false): Promise<Appointment[]> => {
    return []
  },
}

export const appointmentsAPI = {
  listPage: async (
    businessId?: number,
    dateFrom?: string,
    dateTo?: string,
    status?: string,
    offset = 0,
    limit = 50,
    q?: string,
  ): Promise<PaginatedResponse<Appointment>> => {
    if (!businessId) return { count: 0, next: null, previous: null, results: [], offset, limit }
    const params: Record<string, string | number> = { offset, limit }
    if (dateFrom) params.date_from = dateFrom
    if (dateTo) params.date_to = dateTo
    if (status && status !== 'all') params.status = statusToApi(status)
    if (q?.trim()) params.q = q.trim()
    const response = await api.get<RawPage<RawAppointment>>('/businesses/' + businessId + '/appointments', { params })
    const results = response.data.items.map((raw) => mapAppointment(raw))
    return {
      count: response.data.total,
      next: offset + results.length < response.data.total ? String(offset + limit) : null,
      previous: offset > 0 ? String(Math.max(0, offset - limit)) : null,
      results,
      offset: response.data.offset,
      limit: response.data.limit,
    }
  },

  list: async (
    businessId?: number,
    dateFrom?: string,
    dateTo?: string,
    status?: string
  ): Promise<Appointment[]> => {
    return (await appointmentsAPI.listPage(businessId, dateFrom, dateTo, status)).results
  },

  get: async (id: number, businessId?: number): Promise<Appointment> => {
    if (!businessId) throw new Error('businessId is required')
    const appointmentRes = await api.get<RawAppointment>('/businesses/' + businessId + '/appointments/' + id)
    return mapAppointment(appointmentRes.data)
  },

  create: async (
    data: AppointmentFormData & { business: number }
  ): Promise<Appointment> => {
    const payload = {
      date: data.scheduled_at,
      status: 'P',
      service_id: Number(data.service_id),
      customer_id: Number(data.customer_id),
    }

    const response = await api.post<RawAppointment>(
      '/businesses/' + data.business + '/appointments',
      payload
    )

    return mapAppointment(response.data)
  },

  reviewLegacyInterval: async (
    id: number,
    businessId: number,
    duration_minutes: number,
    buffer_minutes: number
  ): Promise<Appointment> => {
    const response = await api.post<RawAppointment>(
      '/businesses/' + businessId + '/appointments/' + id + '/review-legacy-interval',
      { duration_minutes, buffer_minutes }
    )
    return mapAppointment(response.data)
  },

  update: async (
    id: number,
    data: Partial<AppointmentFormData> & { status?: string },
    businessId?: number
  ): Promise<Appointment> => {
    if (!businessId) throw new Error('businessId is required')

    const payload: Record<string, unknown> = {}
    if (data.scheduled_at) payload.scheduled_at = data.scheduled_at
    if (data.customer_id !== undefined) payload.customer_id = Number(data.customer_id)
    if (data.service_id !== undefined) payload.service_id = Number(data.service_id)
    if (data.status !== undefined) payload.status = statusToApi(data.status)

    const response = await api.patch<RawAppointment>(
      '/businesses/' + businessId + '/appointments/' + id,
      payload
    )

    return mapAppointment(response.data)
  },

  delete: async (id: number, businessId?: number): Promise<void> => {
    if (!businessId) throw new Error('businessId is required')
    await api.delete('/businesses/' + businessId + '/appointments/' + id)
  },

  cancel: async (id: number, _notes?: string, businessId?: number): Promise<Appointment> => {
    if (!businessId) throw new Error('businessId is required')

    const response = await api.post<RawAppointment>(
      '/businesses/' + businessId + '/appointments/' + id + '/cancel',
      {}
    )

    return mapAppointment(response.data)
  },

  getAvailability: async (params: AvailabilityParams): Promise<AvailabilityResponse> => {
    const response = await api.get<AvailabilityResponse>(
      `/businesses/${params.business_id}/availability`,
      {
        params: {
          service_id: params.service_id,
          date: params.date,
          preferred_time: params.preferred_time,
        },
      }
    )
    return response.data
  },
}

export const scheduleAPI = {
  list: async (businessId: number): Promise<ScheduleRule[]> => {
    const response = await api.get<any[]>('/schedule-rules/', {
      params: { business_id: businessId },
    })

    return (response.data || []).map((rule) => ({
      id: rule.id,
      business: rule.business_id,
      day_of_week: rule.day_of_week,
      start_time: rule.start_time,
      end_time: rule.end_time,
      is_available: rule.is_available,
      created_at: nowIso(),
      updated_at: nowIso(),
    }))
  },

  get: async (id: number): Promise<ScheduleRule> => {
    throw new Error('Schedule get by id not implemented. id=' + id)
  },

  create: async (
    data: ScheduleFormData & { business: number },
    confirmConflicts = false,
  ): Promise<ScheduleRule> => {
    const { business, ...ruleData } = data
    const response = await api.post<any>('/schedule-rules/', {
      ...ruleData,
      confirm_conflicts: confirmConflicts,
    }, {
      params: { business_id: business },
    })

    const rule = response.data
    return {
      id: rule.id,
      business: rule.business_id,
      day_of_week: rule.day_of_week,
      start_time: rule.start_time,
      end_time: rule.end_time,
      is_available: rule.is_available,
      created_at: nowIso(),
      updated_at: nowIso(),
    }
  },

  update: async (_id: number, _data: Partial<ScheduleFormData>): Promise<ScheduleRule> => {
    throw new Error('Schedule update endpoint not implemented in backend')
  },

  delete: async (id: number): Promise<void> => {
    await api.delete('/schedule-rules/' + id)
  },

  listExceptions: async (
    businessId: number,
    options?: { from?: string; to?: string; includeDeleted?: boolean }
  ): Promise<ScheduleException[]> => {
    const response = await api.get<RawScheduleException[]>('/schedule-exceptions/', {
      params: {
        business_id: businessId,
        from: options?.from,
        to: options?.to,
        include_deleted: options?.includeDeleted ?? false,
      },
    })
    return (response.data || []).map(mapScheduleException)
  },

  createException: async (
    data: ScheduleExceptionFormData & {
      business: number
      confirm_conflicts?: boolean
      appointment_decisions?: Array<{
        appointment_id: number
        action: 'keep' | 'cancel' | 'reschedule'
        new_start?: string
        manual_contact_confirmed?: boolean
      }>
    }
  ): Promise<ScheduleException> => {
    const { business, ...payload } = data
    const response = await api.post<RawScheduleException>('/schedule-exceptions/', payload, {
      params: { business_id: business },
    })
    return mapScheduleException(response.data)
  },

  updateException: async (
    id: number,
    data: Partial<ScheduleExceptionFormData>
  ): Promise<ScheduleException> => {
    const response = await api.patch<RawScheduleException>(
      '/schedule-exceptions/' + id,
      data
    )
    return mapScheduleException(response.data)
  },

  archiveException: async (id: number): Promise<void> => {
    await api.delete('/schedule-exceptions/' + id)
  },
}

export const waitlistAPI = {
  list: async (_businessId: number): Promise<WaitlistEntry[]> => {
    return []
  },
}

export const timeBlocksAPI = {
  list: async (businessId: number): Promise<TimeBlock[]> => {
    const response = await api.get<TimeBlock[]>('/time-blocks/', {
      params: { business_id: businessId },
    })
    return response.data
  },

  create: async (
    businessId: number,
    data: TimeBlockFormData
  ): Promise<TimeBlock> => {
    const response = await api.post<TimeBlock>('/time-blocks/', data, {
      params: { business_id: businessId },
    })
    return response.data
  },

  delete: async (id: number): Promise<void> => {
    await api.delete('/time-blocks/' + id)
  },
}

export const dashboardAPI = {
  getMetrics: async (businessId: number): Promise<DashboardMetrics> => {
    const response = await api.get<DashboardMetrics>('/dashboard/metrics/', {
      params: { business_id: businessId },
    })
    return response.data
  },
}

export const telegramAPI = {
  getActivation: async (businessId: number): Promise<TelegramActivation> => {
    const response = await api.get<TelegramActivation>(
      '/businesses/' + businessId + '/telegram'
    )
    return response.data
  },
  rotateInvite: async (businessId: number): Promise<TelegramActivation> => {
    const response = await api.post<TelegramActivation>(
      '/businesses/' + businessId + '/telegram/rotate-invite'
    )
    return response.data
  },
  unlinkBindings: async (businessId: number): Promise<{ unlinked_count: number }> => {
    const response = await api.delete<{ unlinked_count: number }>(
      '/businesses/' + businessId + '/telegram/bindings'
    )
    return response.data
  },
}

export const ownerTelegramAPI = {
  getActivation: async (businessId: number): Promise<OwnerTelegramActivation> => {
    const response = await api.get<OwnerTelegramActivation>(
      '/businesses/' + businessId + '/owner-telegram'
    )
    return response.data
  },
  unlink: async (businessId: number): Promise<void> => {
    await api.delete('/businesses/' + businessId + '/owner-telegram')
  },
}

export default api
