import { beforeEach, describe, expect, it, vi } from 'vitest'

const { mockGet } = vi.hoisted(() => ({ mockGet: vi.fn() }))

vi.mock('axios', () => {
  const client = {
    get: mockGet,
    post: vi.fn(),
    put: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  }

  return { default: { create: vi.fn(() => client) } }
})

import { appointmentsAPI } from './api'

describe('appointmentsAPI mapping', () => {
  beforeEach(() => vi.clearAllMocks())

  it('uses a safe service label when verified terms lack a service name', async () => {
    mockGet.mockResolvedValue({
      data: {
        id: 12,
        business_id: 4,
        customer_id: 7,
        service_id: 3,
        date: '2026-12-18T14:00:00Z',
        status: 'C',
        reminder_24h_sent: false,
        reminder_2h_sent: false,
        created_at: '2026-12-01T10:00:00Z',
        terms_source: 'new_agreed',
        customer: null,
        service: null,
      },
    })

    const appointment = await appointmentsAPI.get(12, 4)

    expect(appointment.service.name).toBe('Servicio no identificado')
  })
})
