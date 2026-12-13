import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, endpoints } from '../services/api'
import { useStore } from '../context/store'
import { formatPrice, normalizeKenyanMpesaPhone } from '../utils/format'
import { Alert, Loading, ProductImage } from '../components/Primitives'

export default function CheckoutPage() {
  const { cart, cartLoading, cartError, cartTotal, user, token } = useStore()
  const navigate = useNavigate()
  const [values, setValues] = useState({
    full_name: [user?.first_name, user?.last_name].filter(Boolean).join(' '),
    email: user?.email || '',
    phone_number: localStorage.getItem('bbm_customer_phone') || '',
    shipping_address: '',
    city: 'Nairobi',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function update(event) {
    setValues({ ...values, [event.target.name]: event.target.value })
  }

  async function submit(event) {
    event.preventDefault()
    if (!cart.items?.length) {
      setError('Your bag is empty. Add a piece before checking out.')
      return
    }
    let phoneNumber
    try {
      phoneNumber = normalizeKenyanMpesaPhone(values.phone_number)
    } catch (validationError) {
      setError(validationError.message)
      return
    }
    setBusy(true)
    setError('')
    localStorage.setItem('bbm_customer_phone', phoneNumber)
    try {
      const order = await api.post(
        endpoints.createOrder,
        { ...values, phone_number: phoneNumber },
        token,
      )
      try {
        await api.post(endpoints.orderPayment(order.order_number), { phone_number: phoneNumber }, token)
        navigate(`/orders/${encodeURIComponent(order.order_number)}`)
      } catch (paymentError) {
        navigate(`/orders/${encodeURIComponent(order.order_number)}`, {
          state: { paymentLaunchError: paymentError.message },
        })
      }
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  if (cartLoading) return <Loading label="Preparing your checkout…" />
  if (cartError) return <section className="section-wrap empty-state"><Alert>{cartError}</Alert><Link to="/cart" className="button button-outline">Return to bag</Link></section>

  return (
    <section className="section-wrap checkout-page">
      <div className="checkout-title"><span className="eyebrow">Almost yours</span><h1>Let’s make it yours.</h1><p>Just a few details so your new favourite can find its way to you.</p></div>
      {!cart.items?.length ? <div className="empty-state"><h2>Nothing to check out just yet.</h2><Link to="/shop" className="button button-dark">Browse the collection</Link></div> : (
        <div className="checkout-layout">
          <form className="checkout-form" onSubmit={submit}>
            <div className="checkout-step"><span>01</span><div><h2>Where can we find you?</h2><p>Your details help us get everything just right.</p></div></div>
            <Alert>{error}</Alert>
            <div className="checkout-fields">
              <label>Full name<input name="full_name" value={values.full_name} onChange={update} autoComplete="name" required maxLength="150" /></label>
              <label>Email address<input name="email" type="email" value={values.email} onChange={update} autoComplete="email" required /></label>
              <label>Phone number for M-Pesa & delivery<input name="phone_number" type="tel" value={values.phone_number} onChange={update} autoComplete="tel" placeholder="+254 7…" required maxLength="20" /></label>
              <label>Delivery address<input name="shipping_address" value={values.shipping_address} onChange={update} autoComplete="street-address" placeholder="Street, building, apartment…" required maxLength="255" /></label>
              <label>City / town<input name="city" value={values.city} onChange={update} required maxLength="100" /></label>
            </div>
            <div className="checkout-step payment-step"><span>02</span><div><h2>Payment</h2><p>Choose how you’d like to complete your order.</p></div></div>
            <label className="payment-option payment-selected">
              <input className="payment-radio-control" type="radio" name="payment_method" value="mpesa" checked readOnly />
              <div><strong>M-Pesa STK Push</strong><p>Safaricom will send a payment prompt to this number. Your order stays pending until Daraja confirms payment.</p></div>
              <span className="payment-tag">Sandbox</span>
            </label>
            <button type="submit" className="button button-dark place-order" disabled={busy}>{busy ? 'Sending your payment request…' : 'Place order & request STK Push'}</button>
            <p className="checkout-disclaimer">Never share your M-Pesa PIN with the store. A successful order status appears only after backend callback verification.</p>
          </form>
          <aside className="order-summary checkout-summary">
            <h2>Your order</h2>
            <div className="checkout-mini-items">{cart.items.map((item) => <div className="checkout-mini-item" key={item.id}><ProductImage src={item.product.display_image} alt={item.product.name} /><span className="mini-quantity">{item.quantity}</span><div><strong>{item.product.name}</strong><span>{formatPrice(item.product.price)}</span></div><b>{formatPrice(item.subtotal ?? Number(item.product.price) * item.quantity)}</b></div>)}</div>
            <div className="summary-row"><span>Subtotal</span><span>{formatPrice(cartTotal)}</span></div>
            <div className="summary-row"><span>Delivery</span><span>Confirmed after order</span></div>
            <div className="summary-total"><span>Total</span><strong>{formatPrice(cartTotal)}</strong></div>
            <p className="summary-note">Order totals are calculated and validated by the Django API.</p>
          </aside>
        </div>
      )}
    </section>
  )
}
