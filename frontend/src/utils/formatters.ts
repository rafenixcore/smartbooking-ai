/**
 * Formatters for dates, currency, phone numbers, etc.
 */
import { format, parseISO } from 'date-fns'
import { es } from 'date-fns/locale'

export const formatCurrency = (amount: string | number): string => {
  const num = typeof amount === 'string' ? parseFloat(amount) : amount
  return new Intl.NumberFormat('es-DO', {
    style: 'currency',
    currency: 'DOP',
  }).format(num)
}

export const formatDate = (date: string | Date, formatStr = 'PP'): string => {
  const dateObj = typeof date === 'string' ? parseISO(date) : date
  return format(dateObj, formatStr, { locale: es })
}

export const formatDateInZone = (value: string | Date, formatStr = 'PP', timeZone?: string): string => {
  if (!timeZone) return formatDate(value, formatStr)
  const dateObj = value instanceof Date ? value : parseISO(value)
  const parts = new Intl.DateTimeFormat('en-US-u-nu-latn', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(dateObj)
  const p = Object.fromEntries(parts.map(({ type, value: part }) => [type, part]))
  if (formatStr === 'yyyy-MM-dd') return `${p.year}-${p.month}-${p.day}`
  if (formatStr === 'dd/MM/yyyy') return `${p.day}/${p.month}/${p.year}`
  return new Intl.DateTimeFormat('es-DO', { dateStyle: 'medium', timeZone }).format(dateObj)
}

export const formatTime = (date: string | Date): string => {
  const dateObj = typeof date === 'string' ? parseISO(date) : date
  return format(dateObj, 'p', { locale: es })
}

export const formatTimeInZone = (value: string | Date, timeZone?: string): string => {
  if (!timeZone) return formatTime(value)
  const dateObj = value instanceof Date ? value : parseISO(value)
  return new Intl.DateTimeFormat('es-DO', { hour: 'numeric', minute: '2-digit', timeZone }).format(dateObj)
}

export const localInputInZone = (value: string | Date, timeZone: string): string => {
  const dateObj = value instanceof Date ? value : new Date(value)
  const parts = new Intl.DateTimeFormat('en-US-u-nu-latn', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(dateObj)
  const p = Object.fromEntries(parts.map(({ type, value: part }) => [type, part]))
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`
}

export const formatDateTime = (date: string | Date): string => {
  const dateObj = typeof date === 'string' ? parseISO(date) : date
  return format(dateObj, 'PPp', { locale: es })
}

export const formatPhone = (phone: string): string => {
  if (!phone) return ''
  if (phone.startsWith('tg:')) {
    return `Telegram · ${phone.slice(3)}`
  }
  const cleaned = phone.replace(/\D/g, '')
  if (cleaned.length === 10) {
    return `(${cleaned.slice(0, 3)}) ${cleaned.slice(3, 6)}-${cleaned.slice(6)}`
  }
  return phone
}

export const formatDuration = (minutes: number): string => {
  if (minutes < 60) {
    return `${minutes} min`
  }
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  return mins > 0 ? `${hours}h ${mins}min` : `${hours}h`
}

export const getDayName = (dayOfWeek: number): string => {
  const days = [
    'Domingo',
    'Lunes',
    'Martes',
    'Miércoles',
    'Jueves',
    'Viernes',
    'Sábado',
  ]
  return days[dayOfWeek]
}
