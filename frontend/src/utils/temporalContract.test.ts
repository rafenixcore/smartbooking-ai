import { afterEach, describe, expect, it, vi } from 'vitest'
import { formatDateInZone, formatTimeInZone } from './formatters'

afterEach(() => {
  vi.unstubAllEnvs()
})

describe('appointment display timezone contract (T010)', () => {
  it('shows a Santo Domingo appointment at its business wall-clock time in a different browser zone', () => {
    vi.stubEnv('TZ', 'America/Los_Angeles')

    // 09:00 in Santo Domingo (UTC-4) is 13:00Z; the browser currently shows 06:00.
    expect(formatTimeInZone('2026-06-01T13:00:00Z', 'America/Santo_Domingo')).toMatch(/^9:00/)
  })

  it('keeps the business calendar date near local midnight across browser zones', () => {
    vi.stubEnv('TZ', 'America/Los_Angeles')

    // 00:00 on June 1 in Santo Domingo is 04:00Z but still May 31 in Los Angeles.
    expect(formatDateInZone('2026-06-01T04:00:00Z', 'yyyy-MM-dd', 'America/Santo_Domingo')).toBe('2026-06-01')
  })
})
