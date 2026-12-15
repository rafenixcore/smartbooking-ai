import { act, render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import Dashboard from './Dashboard'

const { appointmentsList, currentBusiness } = vi.hoisted(() => ({
  appointmentsList: vi.fn(),
  currentBusiness: {
    id: 3,
    name: 'Consultorio de prueba',
    timezone: 'America/Santo_Domingo',
  },
}))

vi.mock('@/store/businessStore', () => ({
  useBusinessStore: () => ({ currentBusiness }),
}))

vi.mock('@/services/api', () => ({
  dashboardAPI: { getMetrics: vi.fn().mockRejectedValue(new Error('No metrics in test')) },
  appointmentsAPI: { listPage: appointmentsList.mockResolvedValue({ results: [], count: 0 }) },
  businessAPI: { readiness: vi.fn().mockResolvedValue({
    business_id: 3, business_active: true, profile_ready: true, catalog_ready: true, schedule_ready: true,
    travel_ready: true, whatsapp_configured: false, whatsapp_verified: false,
    ready_for_manual_appointments: true, ready_for_whatsapp_appointments: false,
    manual_blockers: [], whatsapp_blockers: ['Vincula WhatsApp'],
  }) },
  servicesAPI: { list: vi.fn().mockRejectedValue(new Error('No services in test')) },
  scheduleAPI: { list: vi.fn().mockRejectedValue(new Error('No schedule in test')) },
}))

describe('Dashboard date range (T010)', () => {
  beforeEach(() => {
    vi.stubEnv('TZ', 'America/Los_Angeles')
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-06-01T03:30:00Z'))
    appointmentsList.mockClear()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllEnvs()
  })

  it('queries appointments using the business date at a UTC/local midnight boundary', async () => {
    await act(async () => {
      render(<MemoryRouter><Dashboard /></MemoryRouter>)
      await Promise.resolve()
      await Promise.resolve()
    })
    // At 03:30Z, Santo Domingo is still 23:30 on the prior calendar day.
    expect(appointmentsList).toHaveBeenCalledWith(3, '2026-05-31', '2026-05-31', undefined, 0, 50)
  })
})
