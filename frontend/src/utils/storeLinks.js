export function instagramProfileUrl(value) {
  if (!value) return ''
  try {
    const url = new URL(value)
    if (
      url.protocol !== 'https:' ||
      !['instagram.com', 'www.instagram.com'].includes(url.hostname.toLowerCase()) ||
      url.pathname.replaceAll('/', '') === ''
    ) return ''
    return url.toString()
  } catch {
    return ''
  }
}
