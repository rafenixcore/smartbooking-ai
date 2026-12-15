import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import BusinessSettings from './BusinessSettings'

const { businessStore, updateBusiness, getTravelMargin, updateTravelMargin } = vi.hoisted(() => ({
  businessStore: {
    currentBusiness: null as null | Record<string, unknown>,
  },
  updateBusiness: vi.fn(),
  getTravelMargin: vi.fn(),
  updateTravelMargin: vi.fn(),
}))

vi.mock('@/store/businessStore', () => ({
  useBusinessStore: () => ({
    currentBusiness: businessStore.currentBusiness,
    updateBusiness,
  }),
}))

vi.mock('@/services/api', () => ({
  ownerTravelAPI: {
    get: getTravelMargin,
    update: updateTravelMargin,
  },
}))

describe('BusinessSettings', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    updateBusiness.mockResolvedValue(undefined)
    getTravelMargin.mockResolvedValue({ travel_minutes: null })
    updateTravelMargin.mockImplementation(async (travel_minutes: number | null) => ({ travel_minutes }))
    businessStore.currentBusiness = {
      id: 3,
      name: 'Estudio de ejemplo',
      phone: '8095551111',
      category: 'legacy-value',
      description: 'Atención por cita',
      address: 'Calle 1',
    }
  })

  it('does not ask for a business category', () => {
    render(<BusinessSettings />)

    expect(screen.queryByLabelText('Categoría')).not.toBeInTheDocument()
  })

  it('does not expose WhatsApp identifiers to business owners', () => {
    render(<BusinessSettings />)

    expect(screen.queryByLabelText('Phone Number ID')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('WABA ID')).not.toBeInTheDocument()
    expect(screen.queryByText(/copia los IDs desde Meta/i)).not.toBeInTheDocument()
  })

  it('does not submit the legacy category when saving business settings', async () => {
    render(<BusinessSettings />)

    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(updateBusiness).toHaveBeenCalledTimes(1))
    const [, payload] = updateBusiness.mock.calls[0]
    expect(payload).not.toHaveProperty('category')
  })

  it('saves an optional booking notice and horizon per business', async () => {
    render(<BusinessSettings />)

    fireEvent.change(screen.getByLabelText('Antelación mínima (horas)'), { target: { value: '1.5' } })
    fireEvent.change(screen.getByLabelText('Máximo de días hacia adelante'), { target: { value: '45' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(updateBusiness).toHaveBeenCalledTimes(1))
    const [, payload] = updateBusiness.mock.calls[0]
    expect(payload.min_booking_notice_minutes).toBe(90)
    expect(payload.max_booking_advance_days).toBe(45)
  })

  it('shows each future appointment when changing address requires review', async () => {
    updateBusiness.mockRejectedValueOnce({ response: { data: { detail: {
      reason: 'address_review_required',
      message: 'Revisa cada cita futura antes de cambiar la dirección.',
      appointments: [{
        id: 8,
        date: '2026-12-01T15:00:00+00:00',
        service_name: 'Consulta',
        address: 'Calle anterior',
        location_source: 'new_agreed',
      }],
    } } } })
    render(<BusinessSettings />)

    fireEvent.change(screen.getByPlaceholderText('Dirección física o referencia'), { target: { value: 'Calle nueva' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    expect(await screen.findByText(/Cita #8/)).toBeInTheDocument()
    expect(screen.getByText('Calle anterior')).toBeInTheDocument()
    expect(screen.getByLabelText(/decisión para la cita #8/i)).toBeInTheDocument()
  })

  it('submits the reviewed location choice for each affected appointment', async () => {
    updateBusiness.mockRejectedValueOnce({ response: { data: { detail: {
      reason: 'address_review_required',
      appointments: [{ id: 8, date: '2026-12-01T15:00:00+00:00', service_name: 'Consulta', address: 'Calle anterior', location_source: 'new_agreed' }],
    } } } })
    render(<BusinessSettings />)
    fireEvent.change(screen.getByPlaceholderText('Dirección física o referencia'), { target: { value: 'Calle nueva' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    const decision = await screen.findByLabelText('Decisión para la cita #8')
    fireEvent.change(decision, { target: { value: 'use_new_address' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(updateBusiness).toHaveBeenCalledTimes(2))
    expect(updateBusiness.mock.calls[1][2]).toEqual({ 8: 'use_new_address' })
  })

  it('saves the configurable start increment per business', async () => {
    render(<BusinessSettings />)

    fireEvent.change(screen.getByLabelText('Incremento entre horas de inicio (minutos)'), {
      target: { value: '10' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(updateBusiness).toHaveBeenCalledTimes(1))
    expect(updateBusiness.mock.calls[0][1].appointment_start_increment_minutes).toBe(10)
  })

  it('saves the shared owner travel margin separately from business settings', async () => {
    render(<BusinessSettings />)

    fireEvent.change(screen.getByLabelText('Tiempo de traslado (minutos)'), { target: { value: '35' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar traslado' }))

    await waitFor(() => expect(updateTravelMargin).toHaveBeenCalledWith(35))
  })

  it('shows appointments affected when the new travel margin is rejected', async () => {
    updateTravelMargin.mockRejectedValueOnce({
      response: {
        data: {
          detail: {
            reason: 'travel_margin_conflicts',
            message: 'Resuelve las citas indicadas antes de cambiarlo',
            affected_pairs: [{
              earlier_appointment_id: 11,
              earlier_business: 'Clínica Norte',
              earlier_start_at: '2026-11-21T09:00-04:00',
              later_appointment_id: 12,
              later_business: 'Clínica Sur',
              later_start_at: '2026-11-21T09:50-04:00',
            }],
          },
        },
      },
    })
    render(<BusinessSettings />)

    fireEvent.change(screen.getByLabelText('Tiempo de traslado (minutos)'), { target: { value: '30' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar traslado' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Cita #11')
    expect(screen.getByRole('alert')).toHaveTextContent('Clínica Sur')
  })
})
