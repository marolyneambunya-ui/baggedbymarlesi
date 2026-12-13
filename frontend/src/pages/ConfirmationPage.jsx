import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api, endpoints } from '../services/api'
import { useStore } from '../context/store'
import { formatPrice } from '../utils/format'
import { Alert, Loading } from '../components/Primitives'

export default function ConfirmationPage() {
  const { orderNumber } = useParams()
  const location = useLocation()
  const { token } = useStore()
  const [order, setOrder] = useState(null)
  const [payment, setPayment] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(location.state?.paymentLaunchError || '')
  const [pollingEnded, setPollingEnded] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    let timer
    const pollingDeadline = Date.now() + 5 * 60 * 1000

    async function refreshPaymentStatus() {
      try {
        const result = await api.get(endpoints.orderPaymentStatus(orderNumber), token)
        if (!active) return
        setOrder(result.order)
        setPayment(result.payment)
        setError('')
        setLoading(false)
        if (result.payment?.status === 'pending') {
          if (Date.now() < pollingDeadline) timer = setTimeout(refreshPaymentStatus, 4000)
          else setPollingEnded(true)
        }
      } catch (requestError) {
        if (!active) return
        setError(requestError.message)
        setLoading(false)
      }
    }

    refreshPaymentStatus()
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [orderNumber, token, refreshKey])

  async function retryPayment() {
    if (!order || !payment) return
    setRetrying(true)
    setError('')
    try {
      await api.post(
        endpoints.orderPayment(order.order_number),
        { phone_number: payment.phone_number || order.phone_number },
        token,
      )
      setPollingEnded(false)
      setRefreshKey((key) => key + 1)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setRetrying(false)
    }
  }

  if (loading) return <Loading label="Checking your order and payment status…" />
  if (!order) return <section className="section-wrap empty-state"><Alert>{error || 'We could not load that order.'}</Alert><Link to="/shop" className="button button-dark">Continue shopping</Link></section>

  const completed = payment?.status === 'completed'
  const pending = payment?.status === 'pending'
  const canRetry = ['failed', 'cancelled'].includes(payment?.status)
  const title = completed ? 'Payment confirmed.' : pending ? 'Check your phone.' : payment ? 'Payment not completed.' : 'Your order is in.'
  const paymentMessage = completed
    ? `M-Pesa receipt: ${payment.mpesa_receipt_number}`
    : payment?.result_description || (payment
      ? 'No successful payment has been confirmed.'
      : 'No payment request is recorded for this order.')

  return (
    <section className="confirmation-page section-wrap">
      <div className={`confirmation-check ${completed ? '' : 'confirmation-pending'}`}>{completed ? '✓' : '…'}</div>
      <span className="eyebrow">{completed ? 'Payment received' : 'Order status'}</span>
      <h1>{title}</h1>
      <p className="confirmation-intro">
        {completed
          ? `Thank you, ${order.full_name}. Safaricom confirmed your payment.`
          : pending
            ? 'An STK Push was requested. Enter your PIN on your phone; this page will update when Daraja sends its callback.'
            : `Thank you, ${order.full_name}. Your order reference is ${order.order_number}.`}
      </p>
      {error && <Alert>{error}</Alert>}
      {pollingEnded && pending && <Alert kind="error">We have not received a payment callback yet. Do not retry if you completed the prompt; contact the store to verify the transaction.</Alert>}
      <div className="confirmation-card">
        <div className="confirmation-card-head"><span>Order reference</span><strong>{order.order_number}</strong></div>
        <div className="confirmation-card-head"><span>Order status</span><strong className={completed ? 'status-paid' : 'status-pending'}>{order.status}</strong></div>
        <div className="confirmation-divider" />
        {order.items?.map((item) => <div className="confirmation-line" key={item.id}><span>{item.product_name} <b>× {item.quantity}</b></span><strong>{formatPrice(item.subtotal ?? Number(item.price) * item.quantity)}</strong></div>)}
        <div className="confirmation-divider" />
        <div className="confirmation-line confirmation-total"><span>Total</span><strong>{formatPrice(order.total_amount)}</strong></div>
        <div className="payment-status-box">
          <span>Payment status</span>
          <strong className={completed ? 'status-paid' : ''}>{payment?.status || 'Not started'}</strong>
          <p>{paymentMessage}</p>
        </div>
      </div>
      {canRetry && <button type="button" className="button button-outline retry-payment" onClick={retryPayment} disabled={retrying}>{retrying ? 'Requesting a new prompt…' : 'Try M-Pesa again'}</button>}
      {pending && !pollingEnded && <p className="polling-note">Checking for a Safaricom confirmation…</p>}
      <Link to="/shop" className="button button-dark confirmation-continue">Continue shopping</Link>
    </section>
  )
}
