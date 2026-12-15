import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Schedule } from './Schedule'

const { currentBusiness, createSchedule, createException } = vi.hoisted(() => ({
  currentBusiness: { id: 7, name: 'Consultorio Norte' },
  createSchedule: vi.fn(),
  createException: vi.fn(),
}))

vi.mock('@/store/businessStore', () => ({
  useBusinessStore: () => ({ currentBusiness }),
}))

vi.mock('@/services/api', () => ({
  scheduleAPI: {
    list: vi.fn().mockResolvedValue([]),
    listExceptions: vi.fn().mockResolvedValue([]),
    create: createSchedule,
    createException,
    archiveException: vi.fn(),
  },
}))

describe('Schedule conflict confirmation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    createSchedule
      .mockRejectedValueOnce({
        response: {
          data: {
            detail: {
              reason: 'schedule_conflicts',
              message: 'Revisa horarios y citas',
              overlapping_business_hours: [{
                business_id: 8,
                business_name: 'Consultorio Sur',
                day_of_week: 1,
                start_time: '10:00',
                end_time: '12:00',
                date: '2026-11-23',
                timezone: 'America/Santo_Domingo',
              }],
              affected_appointments: [{
                appointment_id: 42,
                start_at: '2026-11-30T08:00-05:00',
              }],
            },
          },
        },
      })
      .mockResolvedValueOnce({})
    createException.mockReset()
  })

  it('keeps unconfigured days closed and requires hours before opening them', async () => {
    render(<Schedule />)

    await screen.findByText('Domingo')
    expect(screen.getAllByText('Sin configurar')).toHaveLength(7)

    fireEvent.click(screen.getByLabelText('Domingo'))
    fireEvent.click(screen.getAllByRole('button', { name: 'Guardar' })[0])

    expect(createSchedule).not.toHaveBeenCalled()
  })

  it('shows impacts and requires an explicit second confirmation', async () => {
    render(<Schedule />)

    await screen.findByText('Domingo')
    fireEvent.click(screen.getAllByRole('button', { name: 'Guardar' })[0])

    expect(await screen.findByText('Revisa el impacto del horario')).toBeInTheDocument()
    expect(screen.getByText(/Consultorio Sur/)).toBeInTheDocument()
    expect(screen.getByText(/Cita #42/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Confirmar y guardar horario' }))

    await waitFor(() => expect(createSchedule).toHaveBeenCalledTimes(2))
    expect(createSchedule.mock.calls[1][1]).toBe(true)
  })

  it('previews closure impacts and submits one explicit decision per appointment', async () => {
    createException
      .mockRejectedValueOnce({
        response: {
          status: 409,
          data: {
            detail: {
              code: 'closure_appointment_decisions_required',
              affected_appointments: [{
                appointment_id: 17,
                start_at: '2026-12-01T11:00-04:00',
                service_name: 'Consulta',
                interval_verified: true,
              }],
            },
          },
        },
      })
      .mockResolvedValueOnce({})

    render(<Schedule />)
    await screen.findByText('Domingo')
    fireEvent.change(screen.getByLabelText('Fecha'), { target: { value: '2026-12-01' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar excepción' }))

    expect(await screen.findByText('Citas afectadas por este cierre')).toBeInTheDocument()
    expect(screen.getByText(/Cita #17/)).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Decisión del dueño'), {
      target: { value: 'keep' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Aplicar cierre y decisiones' }))

    await waitFor(() => expect(createException).toHaveBeenCalledTimes(2))
    expect(createException.mock.calls[1][0]).toMatchObject({
      confirm_conflicts: true,
      appointment_decisions: [{ appointment_id: 17, action: 'keep' }],
    })
  })
})
