const API_BASE = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/+$/, '')

async function request(path, { token, ...options } = {}) {
  const headers = new Headers(options.headers || {})
  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) headers.set('Authorization', `Token ${token}`)

  let response
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  } catch {
    throw new Error(`Could not connect to the shop API at ${API_BASE}. Is Django running?`)
  }

  const contentType = response.headers.get('content-type') || ''
  const body = contentType.includes('application/json')
    ? await response.json()
    : await response.text()

  if (!response.ok) {
    const message = typeof body === 'string'
      ? body
      : Object.entries(body || {})
          .map(([key, value]) => {
            const text = Array.isArray(value) ? value.join(' ') : String(value)
            return key === 'detail' ? text : `${key}: ${text}`
          })
          .join(' ')
    const error = new Error(message || `Request failed (${response.status}).`)
    error.status = response.status
    throw error
  }

  return body
}

const json = (method, data) => ({ method, body: JSON.stringify(data) })

export const api = {
  get: (path, token) => request(path, { token }),
  post: (path, data, token) => request(path, { ...json('POST', data), token }),
  patch: (path, data, token) => request(path, { ...json('PATCH', data), token }),
  delete: (path, token) => request(path, { method: 'DELETE', token }),
}

export const endpoints = {
  products: '/products/',
  categories: '/categories/',
  register: '/auth/register/',
  login: '/auth/login/',
  logout: '/auth/logout/',
  me: '/auth/me/',
  cart: '/cart/',
  cartAdd: '/cart/add/',
  cartItem: (id) => `/cart/items/${id}/`,
  cartRemove: (id) => `/cart/items/${id}/remove/`,
  createOrder: '/orders/create/',
  order: (orderNumber) => `/orders/${encodeURIComponent(orderNumber)}/`,
  orderPayment: (orderNumber) => `/orders/${encodeURIComponent(orderNumber)}/pay/`,
  orderPaymentStatus: (orderNumber) => `/orders/${encodeURIComponent(orderNumber)}/payment/`,
}
