const fallbackZones = [
  'America/Santo_Domingo', 'America/Puerto_Rico', 'America/New_York',
  'America/Chicago', 'America/Denver', 'America/Los_Angeles',
  'Europe/Madrid', 'Europe/London', 'UTC',
]

const intlWithTimeZones = Intl as typeof Intl & {
  supportedValuesOf?: (key: 'timeZone') => string[]
}

export const timeZoneOptions = [...new Set([
  'America/Santo_Domingo',
  ...(intlWithTimeZones.supportedValuesOf?.('timeZone') || fallbackZones),
])].sort((a, b) => a.localeCompare(b))
