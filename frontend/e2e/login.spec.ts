import { test, expect } from '@playwright/test'

const mockMetrics = {
  today: {
    total_appointments: 0,
    confirmed: 0,
    pending: 0,
    cancelled: 0,
    revenue: '0',
  },
  week: { total_appointments: 0, revenue: '0', occupancy_rate: 0 },
  month: { total_appointments: 0, revenue: '0', new_customers: 0 },
  top_services: [] as { service_name: string; count: number; revenue: string }[],
  recent_appointments: [],
  upcoming_appointments: [],
}

const mockBusiness = {
  id: 1,
  owner_id: 1,
  name: 'Negocio E2E',
  phone_number: '+18090000000',
  is_active: true,
  daily_notification_enabled: true,
  created_at: '2026-01-01T00:00:00Z',
  onboarding_completed_at: '2026-01-01T00:00:00Z',
}

test.describe('Autenticación (API mockeada)', () => {
  test('login exitoso navega al dashboard', async ({ page }) => {
    await page.route('**/api/auth/token**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          access_token: 'test-access-token',
          refresh: 'test-refresh-token',
          token_type: 'bearer',
          user: {
            id: 1,
            name: 'Usuario E2E',
            email: 'e2e@test.com',
            email_verified: true,
            created_at: new Date().toISOString(),
          },
        }),
      })
    })

    await page.route('**/api/businesses/**', async (route) => {
      const method = route.request().method()
      const u = route.request().url()
      const isList = method === 'GET' && /\/api\/businesses\/?(\?.*)?$/.test(u)
      if (isList) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            items: [mockBusiness],
            total: 1,
            offset: 0,
            limit: 50,
          }),
        })
        return
      }
      if (method === 'GET' && /\/appointments(?:\?.*)?$/.test(u)) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ items: [], total: 0, offset: 0, limit: 50 }),
        })
        return
      }
      if (method === 'GET' && /\/readiness(?:\?.*)?$/.test(u)) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            business_active: true,
            profile_ready: true,
            catalog_ready: true,
            schedule_ready: true,
            travel_ready: true,
            whatsapp_configured: false,
            whatsapp_verified: false,
            whatsapp_blockers: [],
            ready_for_manual_appointments: true,
            ready_for_whatsapp_appointments: false,
          }),
        })
        return
      }
      await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
    })

    await page.route('**/api/dashboard/metrics/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockMetrics),
      })
    })

    await page.goto('/login')
    await expect(page.getByRole('heading', { name: /SmartBooking/i })).toBeVisible()

    await page.getByLabel('Correo electrónico').fill('e2e@test.com')
    await page.getByRole('textbox', { name: 'Contraseña' }).fill('secret123')
    await page.getByRole('button', { name: /Entrar a mi cuenta/i }).click()

    await expect(page).toHaveURL(/\/dashboard/)
    await expect(page.getByRole('heading', { name: 'Resumen', exact: true })).toBeVisible()
    await expect(page.getByText('Negocio E2E', { exact: true }).first()).toBeVisible()
  })

  test('el registro público redirige al acceso por invitación', async ({ page }) => {
    await page.goto('/register')
    await expect(page).toHaveURL(/\/login$/)
    await expect(page.getByText(/el administrador te enviará una invitación por correo/i)).toBeVisible()
  })
})
