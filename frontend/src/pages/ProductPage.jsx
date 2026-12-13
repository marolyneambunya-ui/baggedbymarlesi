import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, endpoints } from '../services/api'
import { useStore } from '../context/store'
import ProductCard from '../components/ProductCard'
import Icon from '../components/Icons'
import { Alert, Loading, ProductImage } from '../components/Primitives'
import { formatPrice } from '../utils/format'

export default function ProductPage() {
  const { slug } = useParams()
  const { products, addToCart } = useStore()
  const [remoteResult, setRemoteResult] = useState({ slug: '', product: null, error: '' })
  const catalogProduct = products.find((item) => item.slug === slug)
  const remoteProduct = remoteResult.slug === slug ? remoteResult.product : null
  const product = catalogProduct || remoteProduct
  const loading = !catalogProduct && remoteResult.slug !== slug
  const error = remoteResult.slug === slug ? remoteResult.error : ''
  const [quantity, setQuantity] = useState(1)
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    if (products.some((item) => item.slug === slug)) return () => { active = false }
    api.get(`${endpoints.products}${encodeURIComponent(slug)}/`)
      .then((data) => { if (active) setRemoteResult({ slug, product: data, error: '' }) })
      .catch((requestError) => { if (active) setRemoteResult({ slug, product: null, error: requestError.message }) })
    return () => { active = false }
  }, [slug, products])

  async function addItem() {
    try {
      await addToCart(product, quantity)
      setNotice(`${product.name} added to your bag.`)
    } catch (requestError) {
      setNotice(requestError.message)
    }
  }

  if (loading) return <Loading label="Finding the details…" />
  if (!product) return <section className="section-wrap empty-state"><h1>We couldn’t find that piece.</h1><p>{error || 'It may have found a new home.'}</p><Link to="/shop" className="button button-dark">Back to the collection</Link></section>

  const related = products.filter((item) => item.id !== product.id && item.category === product.category).slice(0, 4)
  const soldOut = Number(product.stock) < 1

  return (
    <>
      <div className="breadcrumb section-wrap"><Link to="/">Home</Link><span>/</span><Link to="/shop">Shop</Link><span>/</span><span>{product.name}</span></div>
      <section className="product-detail section-wrap">
        <div className="detail-image"><ProductImage src={product.display_image} alt={product.name} /></div>
        <div className="detail-copy">
          <span className="eyebrow">{product.category_name || 'The Marlesi edit'}</span>
          <h1>{product.name}</h1>
          <div className="detail-price">{formatPrice(product.price)}</div>
          <p className="detail-description">{product.description || 'A thoughtfully chosen piece, made to be part of your everyday story.'}</p>
          <div className="stock-status">{soldOut ? 'Currently out of stock' : `${product.stock} ${Number(product.stock) === 1 ? 'piece' : 'pieces'} available`}</div>
          <div className="detail-buy-row">
            <div className="quantity-picker">
              <button type="button" onClick={() => setQuantity(Math.max(1, quantity - 1))} aria-label="Decrease quantity">−</button>
              <span>{quantity}</span>
              <button type="button" onClick={() => setQuantity(Math.min(Number(product.stock) || 1, quantity + 1))} aria-label="Increase quantity">+</button>
            </div>
            <button type="button" className="button button-dark" onClick={addItem} disabled={soldOut}><Icon name="bag" size={18} /> Add to bag</button>
          </div>
          {notice && <Alert kind={notice.includes('added') ? 'success' : 'error'}>{notice}</Alert>}
          <div className="product-details-note"><span><Icon name="pin" size={17} /> Thoughtfully curated in Kenya</span><span>Shipping details shared at checkout</span></div>
        </div>
      </section>
      {related.length > 0 && <section className="section-wrap related-section"><div className="section-heading"><div><span className="eyebrow">In the same mood</span><h2>You may also love</h2></div><Link to="/shop" className="text-link">See all pieces <Icon name="arrow" size={16} /></Link></div><div className="product-grid">{related.map((item) => <ProductCard key={item.id} product={item} />)}</div></section>}
    </>
  )
}
