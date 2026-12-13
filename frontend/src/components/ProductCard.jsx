import { Link } from 'react-router-dom'
import { useStore } from '../context/store'
import { formatPrice } from '../utils/format'
import { ProductImage } from './Primitives'
import Icon from './Icons'

export default function ProductCard({ product, onAdded }) {
  const { addToCart } = useStore()
  const soldOut = Number(product.stock) < 1

  async function addItem() {
    try {
      await addToCart(product)
      onAdded?.(`${product.name} added to your bag.`)
    } catch (error) {
      onAdded?.(error.message, 'error')
    }
  }

  return (
    <article className="product-card">
      <Link to={`/products/${product.slug}`} className="product-image-link" aria-label={`View ${product.name}`}>
        <ProductImage src={product.display_image} alt={product.name} className="product-image" />
        {product.is_best_seller && <span className="product-badge">Bestseller</span>}
        {soldOut && <span className="product-badge badge-sold">Sold out</span>}
      </Link>
      <div className="product-info">
        <div className="product-meta">
          <span>{product.category_name || 'Collection'}</span>
          <span className="product-rating" aria-label="Customer favourite"><Icon name="heart" size={15} /></span>
        </div>
        <Link to={`/products/${product.slug}`} className="product-name">{product.name}</Link>
        <div className="product-bottom">
          <strong>{formatPrice(product.price)}</strong>
          <button type="button" className="quick-add" onClick={addItem} disabled={soldOut} aria-label={`Add ${product.name} to bag`}>
            <Icon name="bag" size={17} />
          </button>
        </div>
      </div>
    </article>
  )
}
