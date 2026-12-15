import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Customers } from './Customers'

const { customersAPI, currentBusiness } = vi.hoisted(() => ({
  customersAPI: {
    list: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
    merge: vi.fn(),
  },
  currentBusiness: { id: 12, name: 'Consultorio Norte' },
}))

vi.mock('@/services/api', () => ({ customersAPI }))
vi.mock('@/store/businessStore', () => ({ useBusinessStore: () => ({ currentBusiness }) }))

describe('Customer duplicate resolution', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    customersAPI.list.mockResolvedValue({
      count: 2,
      offset: 0,
      limit: 50,
      results: [
        { id: 31, business: 12, name: 'María', phone: '+1 (809) 555-0101', is_active: true, created_at: '2026-01-01' },
        { id: 32, business: 12, name: 'Maria P.', phone: '18095550101', is_active: true, created_at: '2026-01-02' },
      ],
    })
    customersAPI.merge.mockResolvedValue({ appointments_moved: 2, waitlist_entries_moved: 1 })
  })

  it('loads a bounded searchable page from the server', async () => {
    render(<Customers />)
    await waitFor(() => expect(customersAPI.list).toHaveBeenCalledWith(12, 0, 50, undefined))

    fireEvent.change(screen.getByPlaceholderText('Buscar por nombre, teléfono o email...'), {
      target: { value: 'María' },
    })
    await waitFor(() => expect(customersAPI.list).toHaveBeenLastCalledWith(12, 0, 50, 'María'))
  })

  it('requires an explicit primary record and submits the other records for merge', async () => {
    render(<Customers />)

    await screen.findByText('Fichas con teléfonos duplicados')
    fireEvent.click(screen.getByRole('button', { name: 'Revisar y unir' }))
    fireEvent.click(screen.getByRole('radio', { name: /Maria P\./ }))
    fireEvent.change(screen.getByLabelText('Nombre que conservará la ficha principal'), {
      target: { value: 'María P.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar unión' }))

    await waitFor(() => expect(customersAPI.merge).toHaveBeenCalledWith(12, {
      primary_customer_id: 32,
      duplicate_customer_ids: [31],
      primary_name: 'María P.',
    }))
  })
})
