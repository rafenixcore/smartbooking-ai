/** Canonical comparison key; does not infer or add a country calling code. */
export function normalizeCustomerPhone(value: string): string {
  const phone = String(value || '').trim()
  if (phone.startsWith('tg:')) return phone
  return phone.replace(/\D/g, '')
}
