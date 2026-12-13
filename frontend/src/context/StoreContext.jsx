import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, endpoints } from '../services/api'
import { StoreContext } from './store'

const CART_STORAGE_KEY = 'bbm_guest_cart'
const TOKEN_STORAGE_KEY = 'bbm_token'
const USER_STORAGE_KEY = 'bbm_user'

function readGuestCart() {
  try {
    return JSON.parse(localStorage.getItem(CART_STORAGE_KEY) || '[]')
  } catch {
    return []
  }
}

function readUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_STORAGE_KEY) || 'null')
  } catch {
    return null
  }
}

function guestCartItem(product, quantity) {
  return { id: `guest-${product.id}`, product, quantity, subtotal: Number(product.price) * quantity }
}

function normalizeCart(cart) {
  return {
    ...cart,
    items: cart.items || [],
    total_items: cart.total_items ?? (cart.items || []).reduce((sum, item) => sum + item.quantity, 0),
    total_amount: cart.total_amount ?? (cart.items || []).reduce((sum, item) => sum + Number(item.subtotal), 0),
  }
}

export function StoreProvider({ children }) {
  const [products, setProducts] = useState([])
  const [categories, setCategories] = useState([])
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [catalogError, setCatalogError] = useState('')
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY) || '')
  const [user, setUser] = useState(readUser)
  const [cart, setCart] = useState(() => normalizeCart({ items: readGuestCart() }))
  const [cartLoading, setCartLoading] = useState(Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)))
  const [cartError, setCartError] = useState('')
  const cartLoadRef = useRef({ token: '', promise: null })

  const loadCatalog = useCallback(async () => {
    setCatalogLoading(true)
    setCatalogError('')
    try {
      const [productData, categoryData] = await Promise.all([
        api.get(endpoints.products),
        api.get(endpoints.categories),
      ])
      setProducts(Array.isArray(productData) ? productData : productData.results || [])
      setCategories(Array.isArray(categoryData) ? categoryData : categoryData.results || [])
    } catch (error) {
      setCatalogError(error.message)
    } finally {
      setCatalogLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([api.get(endpoints.products), api.get(endpoints.categories)])
      .then(([productData, categoryData]) => {
        if (!active) return
        setProducts(Array.isArray(productData) ? productData : productData.results || [])
        setCategories(Array.isArray(categoryData) ? categoryData : categoryData.results || [])
      })
      .catch((error) => { if (active) setCatalogError(error.message) })
      .finally(() => { if (active) setCatalogLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!token) return

    let active = true
    if (cartLoadRef.current.token !== token) {
      const promise = (async () => {
        const currentUser = await api.get(endpoints.me, token)
        const guestItems = readGuestCart()
        for (const item of guestItems) {
          await api.post(endpoints.cartAdd, { product_id: item.product.id, quantity: item.quantity }, token)
          const remainingItems = readGuestCart().filter((guestItem) => guestItem.id !== item.id)
          if (remainingItems.length) localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(remainingItems))
          else localStorage.removeItem(CART_STORAGE_KEY)
        }
        const customerCart = await api.get(endpoints.cart, token)
        return { currentUser, customerCart }
      })()
      cartLoadRef.current = { token, promise }
    }

    cartLoadRef.current.promise
      .then(({ currentUser, customerCart }) => {
        if (!active) return
        setUser(currentUser)
        localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(currentUser))
        localStorage.removeItem(CART_STORAGE_KEY)
        setCart(normalizeCart(customerCart))
      })
      .catch((error) => {
        if (!active) return
        setCartError(error.message)
        if (error.status === 401) {
          localStorage.removeItem(TOKEN_STORAGE_KEY)
          localStorage.removeItem(USER_STORAGE_KEY)
          setToken('')
          setUser(null)
          setCart(normalizeCart({ items: readGuestCart() }))
        }
        cartLoadRef.current = { token: '', promise: null }
      })
      .finally(() => {
        if (active) setCartLoading(false)
      })
    return () => { active = false }
  }, [token])

  const addToCart = useCallback(async (product, quantity = 1) => {
    const amount = Math.max(1, Number(quantity) || 1)
    if (token) {
      const updatedCart = await api.post(endpoints.cartAdd, { product_id: product.id, quantity: amount }, token)
      setCart(normalizeCart(updatedCart))
      return
    }
    const items = readGuestCart()
    const existing = items.find((item) => item.product.id === product.id)
    const next = existing
      ? items.map((item) => item.product.id === product.id ? guestCartItem(product, item.quantity + amount) : item)
      : [...items, guestCartItem(product, amount)]
    localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(next))
    setCart(normalizeCart({ items: next }))
  }, [token])

  const updateCartItem = useCallback(async (itemId, quantity) => {
    if (token && !String(itemId).startsWith('guest-')) {
      const updatedCart = await api.patch(endpoints.cartItem(itemId), { quantity }, token)
      setCart(normalizeCart(updatedCart))
      return
    }
    const next = readGuestCart()
      .map((item) => item.id === itemId ? guestCartItem(item.product, Number(quantity)) : item)
      .filter((item) => item.quantity > 0)
    localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(next))
    setCart(normalizeCart({ items: next }))
    setCartError('')
  }, [token])

  const removeCartItem = useCallback(async (itemId) => {
    if (token && !String(itemId).startsWith('guest-')) {
      const updatedCart = await api.delete(endpoints.cartRemove(itemId), token)
      setCart(normalizeCart(updatedCart))
      return
    }
    const next = readGuestCart().filter((item) => item.id !== itemId)
    localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(next))
    setCart(normalizeCart({ items: next }))
    setCartError('')
  }, [token])

  const login = useCallback(async (credentials) => {
    const result = await api.post(endpoints.login, credentials)
    localStorage.setItem(TOKEN_STORAGE_KEY, result.token)
    localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(result.user))
    setUser(result.user)
    setCartLoading(true)
    setCartError('')
    setToken(result.token)
    return result
  }, [])

  const register = useCallback(async (details) => {
    const result = await api.post(endpoints.register, details)
    localStorage.setItem(TOKEN_STORAGE_KEY, result.token)
    localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(result.user))
    setUser(result.user)
    setCartLoading(true)
    setCartError('')
    setToken(result.token)
    return result
  }, [])

  const logout = useCallback(async () => {
    if (token) await api.post(endpoints.logout, {}, token)
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    localStorage.removeItem(USER_STORAGE_KEY)
    setToken('')
    setUser(null)
    setCart(normalizeCart({ items: readGuestCart() }))
    setCartLoading(false)
    setCartError('')
  }, [token])

  const value = useMemo(() => ({
    products,
    categories,
    catalogLoading,
    catalogError,
    reloadCatalog: loadCatalog,
    user,
    token,
    login,
    register,
    logout,
    cart,
    cartLoading,
    cartError,
    addToCart,
    updateCartItem,
    removeCartItem,
    cartCount: Number(cart.total_items) || 0,
    cartTotal: Number(cart.total_amount) || 0,
  }), [
    products, categories, catalogLoading, catalogError, loadCatalog, user, token,
    login, register, logout, cart, cartLoading, cartError, addToCart,
    updateCartItem, removeCartItem,
  ])

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}
