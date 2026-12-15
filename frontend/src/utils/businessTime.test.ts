import { describe, expect, it } from 'vitest'
import { dateInBusinessZone, localDateTimeToUtcIso } from './businessTime'

describe('business timezone conversions', () => {
  it('returns the business calendar day across a browser midnight boundary', () => {
    expect(dateInBusinessZone('2026-06-01T03:30:00Z', 'America/Santo_Domingo')).toBe('2026-05-31')
  })

  it('converts a local manual input into the real UTC instant', () => {
    expect(localDateTimeToUtcIso('2026-06-01T09:00', 'America/Santo_Domingo'))
      .toBe('2026-06-01T13:00:00.000Z')
  })

  it('rejects nonexistent and repeated local times', () => {
    expect(() => localDateTimeToUtcIso('2026-03-08T02:30', 'America/New_York')).toThrow(/does not exist/)
    expect(() => localDateTimeToUtcIso('2026-11-01T01:30', 'America/New_York')).toThrow(/ambiguous/)
  })
})
