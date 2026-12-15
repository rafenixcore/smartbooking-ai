/**
 * SmartBooking AI - TypeScript Types
 */

// ============================================================================
// AUTH TYPES
// ============================================================================

export interface User {
  id: string
  email: string
  name: string
  role: 'owner' | 'staff'
  email_verified?: boolean
  created_at?: string
}

export interface LoginCredentials {
  email: string
  password: string
}

export interface LoginResponse {
  access: string
  refresh: string
  user: User
}

// ============================================================================
// OWNER & BUSINESS TYPES
// ============================================================================

export interface Owner {
  id: number
  name: string
  email: string
  phone?: string
  created_at: string
  updated_at: string
}

export interface Business {
  id: number
  owner: number
  name: string
  category?: string | null
  description?: string
  phone: string
  email?: string
  address?: string
  latitude?: number
  longitude?: number
  timezone: string
  min_booking_notice_minutes?: number | null
  max_booking_advance_days?: number | null
  appointment_start_increment_minutes?: number
  config_json?: Record<string, unknown>
  is_active: boolean
  daily_notification_enabled: boolean
  onboarding_completed_at?: string | null
  created_at: string
  updated_at: string
}

export interface BusinessFormData {
  name: string
  phone: string
  description?: string
  address?: string
  timezone?: string
  min_booking_notice_minutes?: number | null
  max_booking_advance_days?: number | null
  appointment_start_increment_minutes?: number
}

export interface BusinessReadiness {
  business_id: number
  business_active: boolean
  profile_ready: boolean
  catalog_ready: boolean
  schedule_ready: boolean
  travel_ready: boolean
  whatsapp_configured: boolean
  whatsapp_verified: boolean
  ready_for_manual_appointments: boolean
  ready_for_whatsapp_appointments: boolean
  manual_blockers: string[]
  whatsapp_blockers: string[]
}

export interface OwnerInvitationPreview {
  email: string
  expires_at: string
}

// ============================================================================
// SERVICE TYPES
// ============================================================================

export interface Service {
  id: number
  business: number
  business_name?: string
  name: string
  description?: string
  duration_minutes: number // minutes
  buffer_minutes: number // minutes
  buffer_configured?: boolean
  price: string // decimal
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ServiceFormData {
  name: string
  description?: string
  duration_minutes: number
  buffer_minutes: number | ''
  price: number | string
  is_active: boolean
}

// ============================================================================
// SCHEDULE TYPES
// ============================================================================

export type DayOfWeek = 0 | 1 | 2 | 3 | 4 | 5 | 6

export interface ScheduleRule {
  id: number
  business: number
  day_of_week: number
  start_time: string // HH:MM format
  end_time: string // HH:MM format
  is_available: boolean
  created_at: string
  updated_at: string
}

export interface ScheduleFormData {
  day_of_week: number
  start_time: string
  end_time: string
  is_available: boolean
}

export type ScheduleExceptionType = 'block' | 'open'

export interface ScheduleException {
  id: number
  business_id: number
  date: string
  type: ScheduleExceptionType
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

export interface ScheduleExceptionFormData {
  date: string
  type: ScheduleExceptionType
  all_day: boolean
  start_time?: string
  end_time?: string
  reason?: string
}

export interface TimeBlock {
  id: number
  business_id: number
  start_at: string
  end_at: string
  reason?: string
}

export interface TimeBlockFormData {
  start_at: string
  end_at: string
  reason?: string
}

// ============================================================================
// CUSTOMER TYPES
// ============================================================================

export interface Customer {
  id: number
  business: number
  business_name?: string
  name: string
  phone: string
  email?: string
  notes?: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface CustomerFormData {
  name: string
  phone: string
  email?: string
  notes?: string
  is_active?: boolean
}

// ============================================================================
// APPOINTMENT TYPES
// ============================================================================

export type AppointmentStatus =
  | 'pending'
  | 'confirmed'
  | 'completed'
  | 'cancelled'
  | 'unknown'

export interface Appointment {
  id: number
  business: number
  business_name?: string
  customer: {
    id: number
    name: string
    phone: string
  }
  service: {
    id: number
    name: string
    duration_minutes: number
    price: string
  }
  scheduled_at: string // ISO datetime
  status: AppointmentStatus
  cancellation_notes?: string
  reminder_24h_sent: boolean
  reminder_2h_sent: boolean
  created_at: string
  updated_at: string
  terms_source?: string
  buffer_minutes_snapshot?: number
  location_address_snapshot?: string
  location_source?: string
  operational_interval_confirmed?: boolean
}

export interface AppointmentFormData {
  customer_id: number | string
  service_id: number | string
  scheduled_at: string
}

// ============================================================================
// AVAILABILITY TYPES
// ============================================================================

export interface TimeSlot {
  start_time: string // "09:00 AM"
  start_datetime: string // ISO datetime
  end_datetime: string // ISO datetime
  is_preferred: boolean
}

export interface AvailabilityResponse {
  date: string
  service_id: number
  service_name: string
  available_slots: TimeSlot[]
}

export interface AvailabilityParams {
  business_id: number
  service_id: number
  date: string // YYYY-MM-DD
  preferred_time?: string
}

// ============================================================================
// WAITLIST TYPES
// ============================================================================

export type WaitlistStatus = 'pending' | 'offered' | 'accepted' | 'expired'

export interface WaitlistEntry {
  id: number
  business: number
  customer: number
  customer_name?: string
  customer_phone?: string
  service: number
  service_name?: string
  preferred_date?: string
  preferred_time?: string
  status: WaitlistStatus
  offered_at?: string
  created_at: string
  updated_at: string
}

// ============================================================================
// DASHBOARD METRICS TYPES
// ============================================================================

export interface DashboardMetrics {
  today: {
    total_appointments: number
    confirmed: number
    pending: number
    cancelled: number
    revenue: string
  }
  week: {
    total_appointments: number
    revenue: string
    occupancy_rate: number
  }
  month: {
    total_appointments: number
    revenue: string
    new_customers: number
  }
  top_services: Array<{
    service_name: string
    count: number
    revenue: string
  }>
  recent_appointments: Appointment[]
  upcoming_appointments: Appointment[]
}

export interface TelegramActivation {
  deep_link: string
  invite_token: string
  bot_username: string
  has_first_contact: boolean
  active_binding_count: number
}

export interface OwnerTelegramActivation {
  deep_link: string
  activation_token: string
  payload: string
  bot_username: string
  has_active_binding: boolean
  activation_expires_at: string
}

// ============================================================================
// API RESPONSE TYPES
// ============================================================================

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
  offset?: number
  limit?: number
}

export interface ApiError {
  detail?: string
  [key: string]: any
}

// ============================================================================
// CALENDAR EVENT TYPES (for react-big-calendar)
// ============================================================================

export interface CalendarEvent {
  id: number
  title: string
  start: Date
  end: Date
  resource: Appointment
}
