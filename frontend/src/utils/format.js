export function formatPrice(value) {
  return `KES ${Number(value || 0).toLocaleString('en-KE', { maximumFractionDigits: 2 })}`
}

export function normalizeKenyanMpesaPhone(value) {
  const digits = String(value || '').replace(/\D/g, '')
  const normalized = digits.startsWith('0') ? `254${digits.slice(1)}` : digits
  if (!/^254[17]\d{8}$/.test(normalized)) {
    throw new Error('Enter a valid Kenyan M-Pesa number, such as 0712345678 or +254712345678.')
  }
  return normalized
}
