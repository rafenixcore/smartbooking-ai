import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import Sidebar from './Sidebar'
import { useAuthStore } from '@/store/authStore'
import { useBusinessStore } from '@/store/businessStore'

describe('Sidebar', () => {
  beforeEach(() => {
    useAuthStore.setState({ user: { id: 1, name: 'Admin', email: 'admin@example.test' } as never })
    useBusinessStore.setState({
      businesses: [], currentBusiness: null, isLoading: false, error: null,
    })
  })

  it('does not advertise Telegram while that channel is paused', () => {
    render(<MemoryRouter><Sidebar /></MemoryRouter>)
    expect(screen.queryByRole('link', { name: 'Telegram' })).not.toBeInTheDocument()
  })

  it('lets the owner switch businesses and excludes suspended ones', () => {
    const activeOne = { id: 1, name: 'Clínica Centro', is_active: true } as never
    const activeTwo = { id: 2, name: 'Consultorio Norte', is_active: true } as never
    const suspended = { id: 3, name: 'Consultorio suspendido', is_active: false } as never
    useBusinessStore.setState({
      businesses: [activeOne, activeTwo, suspended],
      currentBusiness: activeOne,
      isLoading: false,
      error: null,
    })

    render(<MemoryRouter><Sidebar /></MemoryRouter>)

    const selector = screen.getByRole('combobox', { name: 'Negocio actual' })
    expect(screen.getByRole('option', { name: 'Clínica Centro' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Consultorio Norte' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Consultorio suspendido' })).not.toBeInTheDocument()

    fireEvent.change(selector, { target: { value: '2' } })

    expect(useBusinessStore.getState().currentBusiness).toBe(activeTwo)
  })
})
