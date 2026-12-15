type LocalParts = { year: number; month: number; day: number; hour: number; minute: number; second: number }

function partsAt(date: Date, timeZone: string): LocalParts {
  const parts = new Intl.DateTimeFormat('en-US-u-nu-latn', {
    timeZone,
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(date)
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]))
  return {
    year: Number(values.year), month: Number(values.month), day: Number(values.day),
    hour: Number(values.hour), minute: Number(values.minute), second: Number(values.second),
  }
}

export function dateInBusinessZone(value: Date | string, timeZone: string): string {
  const date = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(date.getTime())) throw new RangeError('Invalid date')
  const p = partsAt(date, timeZone)
  return `${p.year.toString().padStart(4, '0')}-${String(p.month).padStart(2, '0')}-${String(p.day).padStart(2, '0')}`
}

export function localDateTimeToUtcIso(value: string, timeZone: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value)
  if (!match) throw new RangeError('Invalid local date and time')
  const [, year, month, day, hour, minute] = match
  const localEpoch = Date.UTC(Number(year), Number(month) - 1, Number(day), Number(hour), Number(minute))
  const offsets = new Set<number>()
  for (let delta = -48; delta <= 48; delta += 6) {
    const instant = new Date(localEpoch + delta * 60 * 60 * 1000)
    const p = partsAt(instant, timeZone)
    const represented = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second)
    offsets.add((represented - instant.getTime()) / 60000)
  }
  const candidates = new Set<number>()
  for (const offset of offsets) {
    const instant = localEpoch - offset * 60000
    const p = partsAt(new Date(instant), timeZone)
    if (p.year === Number(year) && p.month === Number(month) && p.day === Number(day)
      && p.hour === Number(hour) && p.minute === Number(minute)) candidates.add(instant)
  }
  if (candidates.size === 0) throw new RangeError('This local time does not exist in the business timezone')
  if (candidates.size > 1) throw new RangeError('This local time is ambiguous in the business timezone')
  return new Date([...candidates][0]).toISOString()
}
