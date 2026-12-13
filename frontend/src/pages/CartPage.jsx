import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useStore } from '../context/store'
import { formatPrice } from '../utils/format'
import { Alert, Loading, ProductImage } from '../components/Primitives'
import Icon from '../components/Icons'

export default function CartPage() {
  const { cart, cartLoading, cartError, updateCartItem, removeCartItem, token } = useStore()
  const [error, setError] = useState('')
  const [removingId, setRemovingId] = useState(null)

  async function changeQuantity(item, quantity) {
    setError('')
    try {
      await updateCartItem(item.id, quantity)
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  async function removeItem(item) {
    setRemovingId(item.id)
    setError('')
    try {
      await removeCartItem(item.id)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setRemovingId(null)
    }
  }

  if (cartLoading) return <Loading label="Gathering your favourites…" />
  const items = cart.items || []
  const total = Number(cart.total_amount) || 0

  return (
    <section className="section-wrap cart-page">
      <div className="cart-heading"><span className="eyebrow">Your lovely finds</span><h1>Your bag<span className="cart-heading-count"> ({items.length})</span></h1></div>
      {(error || cartError) && <Alert>{error || cartError}</Alert>}
      {!items.length ? (
        <div className="empty-state cart-empty"><span className="empty-mark"><Icon name="bag" size={30} /></span><h2>Your bag is taking a little breather.</h2><p>It’s a lovely day to find something you’ll love.</p><Link to="/shop" className="button button-dark">Explore the collection <Icon name="arrow" size={17} /></Link></div>
      ) : (
        <div className="cart-layout">
          <div className="cart-items">
            {items.map((item) => {
              const product = item.product
              const itemId = item.id
              const price = Number(product.price)
              return (
                <article className="cart-item" key={itemId}>
                  <Link to={`/products/${product.slug}`} className="cart-item-image"><ProductImage src={product.display_image} alt={product.name} /></Link>
                  <div className="cart-item-content">
                    <span className="eyebrow">{product.category_name || 'Marlesi edit'}</span>
                    <Link to={`/products/${product.slug}`} className="cart-item-name">{product.name}</Link>
                    <span className="cart-item-price">{formatPrice(price)}</span>
                    <div className="cart-item-controls">
                      <div className="quantity-picker">
                        <button type="button" onClick={() => changeQuantity(item, item.quantity - 1)} aria-label={`Decrease ${product.name} quantity`}>−</button>
                        <span>{item.quantity}</span>
                        <button type="button" disabled={item.quantity >= Number(product.stock)} onClick={() => changeQuantity(item, item.quantity + 1)} aria-label={`Increase ${product.name} quantity`}>+</button>
                      </div>
                      <button type="button" className="remove-link" disabled={removingId === itemId} onClick={() => removeItem(item)}>{removingId === itemId ? 'Removing…' : 'Remove'}</button>
                    </div>
                  </div>
                  <strong className="cart-line-total">{formatPrice(item.subtotal ?? price * item.quantity)}</strong>
                </article>
              )
            })}
            <Link to="/shop" className="text-link back-to-shop"><Icon name="arrow" size={16} className="arrow-back" /> Continue shopping</Link>
          </div>
          <aside className="order-summary">
            <h2>Just a little recap</h2>
            <div className="summary-row"><span>Subtotal</span><span>{formatPrice(total)}</span></div>
            <div className="summary-row"><span>Delivery</span><span>Calculated at checkout</span></div>
            <div className="summary-total"><span>Total</span><strong>{formatPrice(total)}</strong></div>
            <Link to="/checkout" className="button button-dark summary-checkout">Continue to checkout <Icon name="arrow" size={17} /></Link>
            {!token && <p className="summary-note">You can check out after signing in or creating an account.</p>}
            <p className="summary-note">M-Pesa payment is requested securely from the backend during checkout.</p>
          </aside>
        </div>
      )}
    </section>
  )
}
