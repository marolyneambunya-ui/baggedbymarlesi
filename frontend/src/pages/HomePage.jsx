import { Link } from 'react-router-dom'
import { useState } from 'react'
import { useStore } from '../context/store'
import ProductCard from '../components/ProductCard'
import Icon from '../components/Icons'
import { Alert, ProductImage } from '../components/Primitives'

const categoryPhotos = [
  'https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=800&q=85',
  'https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=800&q=85',
  'https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=800&q=85',
]

export default function HomePage() {
  const { products, categories, catalogLoading, catalogError, reloadCatalog } = useStore()
  const [notice, setNotice] = useState('')
  const [noticeKind, setNoticeKind] = useState('success')
  const reportCartAction = (message, kind = 'success') => {
    setNotice(message)
    setNoticeKind(kind)
  }
  const featured = products.filter((product) => product.is_featured || product.is_best_seller).slice(0, 4)
  const arrivals = [...products].slice(0, 4)

  return (
    <>
      <section className="hero-section">
        <div className="hero-copy">
          <span className="eyebrow">The art of carrying well</span>
          <h1>Carry your<br /><em>own story.</em></h1>
          <p>Meet the bags that make every day feel a little more like you. Thoughtfully chosen, effortlessly beautiful.</p>
          <Link to="/shop" className="button button-dark hero-cta">Discover the collection <Icon name="arrow" size={17} /></Link>
          <div className="hero-signature"><span className="signature-mark">M.</span><span>Curated with love<br />in Nairobi, Kenya</span></div>
        </div>
        <div className="hero-visual">
          <div className="hero-photo">
            <ProductImage src="https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=1400&q=90" alt="Elegant tan handbag from the Marlesi collection" className="hero-product-image" />
          </div>
          <div className="hero-note"><span>01</span><span>Everyday<br />elegance</span></div>
          <div className="hero-stamp">MADE FOR<br />YOUR MOMENTS</div>
        </div>
        <div className="hero-index">SCROLL TO EXPLORE <span>↓</span></div>
      </section>

      <section className="promise-strip">
        <span>Thoughtful design</span><i>✳</i><span>Made for real life</span><i>✳</i><span>Kenyan at heart</span><i>✳</i><span>Always your story</span>
      </section>

      <section className="home-about section-wrap" aria-labelledby="home-about-title">
        <div className="home-about-intro">
          <span className="eyebrow">A little about us</span>
          <h2 id="home-about-title">Style that feels like <em>you.</em></h2>
          <p>Bagged by Marlesi is a Nairobi handbag boutique offering stylish, elegant and practical handbags for women. We believe the right bag can make every day feel a little more special.</p>
        </div>
        <div className="home-about-details">
          <article className="home-about-card">
            <span className="home-about-icon"><Icon name="pin" size={21} /></span>
            <div><span className="eyebrow">Our location</span><h3>Downtown Nairobi, Kenya</h3></div>
          </article>
          <article className="home-about-card mission-card">
            <span className="home-about-icon"><Icon name="heart" size={21} /></span>
            <div><span className="eyebrow">Our mission</span><p>To help women express their personal style and confidence through beautiful, stylish and practical handbags.</p></div>
          </article>
        </div>
      </section>

      <section className="section-wrap featured-section">
        <div className="section-heading">
          <div><span className="eyebrow">The Marlesi edit</span><h2>Pieces to fall for</h2></div>
          <Link to="/shop" className="text-link">Shop the collection <Icon name="arrow" size={16} /></Link>
        </div>
        {catalogError && <Alert>{catalogError} <button type="button" className="inline-retry" onClick={reloadCatalog}>Try again</button></Alert>}
        {notice && <Alert kind={noticeKind}>{notice}</Alert>}
        {catalogLoading ? <div className="skeleton-grid">{[1, 2, 3, 4].map((item) => <div className="skeleton-card" key={item} />)}</div>
          : featured.length ? <div className="product-grid">{featured.map((product) => <ProductCard key={product.id} product={product} onAdded={reportCartAction} />)}</div>
            : !catalogError && <div className="empty-catalog"><span className="empty-mark">M.</span><h3>Your next favourite is on its way.</h3><p>Our collection is being curated. Check back soon.</p><Link to="/shop" className="text-link">Explore the shop <Icon name="arrow" size={16} /></Link></div>}
      </section>

      {categories.length > 0 && (
        <section className="category-section">
          <div className="section-wrap">
            <div className="section-heading">
              <div><span className="eyebrow">Find your kind of lovely</span><h2>Shop by mood</h2></div>
              <Link to="/shop" className="text-link">View everything <Icon name="arrow" size={16} /></Link>
            </div>
            <div className="category-grid">
              {categories.slice(0, 3).map((category, index) => (
                <Link to={`/shop?category=${encodeURIComponent(category.slug)}`} className="category-tile" key={category.id}>
                  <ProductImage src={category.display_image || categoryPhotos[index % categoryPhotos.length]} alt={category.name} className="category-photo" />
                  <span className="category-overlay" />
                  <span className="category-label"><span>{category.name}</span><Icon name="arrow" size={18} /></span>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}

      <section className="new-arrivals section-wrap">
        <div className="arrival-copy">
          <span className="eyebrow">Fresh from the edit</span>
          <h2>New things,<br /><em>new feelings.</em></h2>
          <p>Little details. Lovely textures. Pieces that make you pause before you leave the house.</p>
          <Link to="/shop" className="text-link">Meet your new favourite <Icon name="arrow" size={16} /></Link>
        </div>
        <div className="arrival-products">
          {catalogLoading ? <div className="arrival-placeholder" /> : arrivals.slice(0, 2).map((product) => (
            <ProductCard key={product.id} product={product} onAdded={reportCartAction} />
          ))}
          {!catalogLoading && !arrivals.length && <div className="arrival-empty">New arrivals are coming soon.</div>}
        </div>
      </section>

      <section className="story-banner">
        <div className="story-banner-image"><ProductImage src="https://images.unsplash.com/photo-1591561954557-26941169b49e?auto=format&fit=crop&w=1200&q=85" alt="A thoughtfully styled handbag" className="story-photo" /></div>
        <div className="story-banner-copy">
          <span className="eyebrow">A little more personal</span>
          <h2>Not just a bag.<br /><em>A feeling.</em></h2>
          <p>For morning plans and last-minute adventures. For all the things you carry—and all the things you are.</p>
          <Link to="/about" className="button button-outline">Get to know us <Icon name="arrow" size={17} /></Link>
        </div>
      </section>

      <section className="testimonial-section">
        <span className="eyebrow">A Marlesi promise</span>
        <div className="testimonial-stars" aria-hidden="true">✳</div>
        <blockquote>“Your everyday can be beautiful, too.”</blockquote>
        <span className="testimonial-byline">Thoughtfully curated in Nairobi</span>
      </section>

      <section className="home-contact" aria-labelledby="home-contact-title">
        <div className="home-contact-copy">
          <span className="eyebrow">We’d love to hear from you</span>
          <h2 id="home-contact-title">Let’s keep in touch.</h2>
          <p>Questions about a bag or ready to find your new favourite? Reach us on your preferred channel.</p>
          <Link to="/contact" className="button button-dark">Contact us <Icon name="arrow" size={17} /></Link>
        </div>
        <div className="contact-social-links" aria-label="Contact Bagged by Marlesi">
          <a className="social-link" href="tel:0700504297" aria-label="Call Bagged by Marlesi at 0700504297"><Icon name="phone" size={23} /><span>Call</span></a>
          <a className="social-link" href="https://wa.me/254700504297" target="_blank" rel="noopener noreferrer" aria-label="Chat with Bagged by Marlesi on WhatsApp"><Icon name="whatsapp" size={23} /><span>WhatsApp</span></a>
          <a className="social-link" href="https://www.instagram.com/_marlesi/" target="_blank" rel="noopener noreferrer" aria-label="Visit Bagged by Marlesi on Instagram"><Icon name="instagram" size={23} /><span>Instagram</span></a>
        </div>
      </section>

      <section className="newsletter-strip">
        <div><span className="eyebrow">Notes from the boutique</span><h2>Good things, occasionally.</h2><p>New arrivals, little inspirations, and a reason to treat yourself.</p></div>
        <Link to="/contact" className="button button-light">Stay in touch <Icon name="arrow" size={17} /></Link>
      </section>
    </>
  )
}
