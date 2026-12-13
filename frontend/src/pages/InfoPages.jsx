import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, PageIntro, ProductImage } from '../components/Primitives'
import Icon from '../components/Icons'

const CONTACT_EMAIL = import.meta.env.VITE_CONTACT_EMAIL || ''
const INSTAGRAM_URL = 'https://www.instagram.com/_marlesi/'

function AboutPage() {
  return (
    <>
      <div className="info-hero about-hero">
        <ProductImage src="https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=1600&q=85" alt="A beautiful handbag ready for your everyday" />
        <div className="info-hero-caption"><span className="eyebrow">A little about us</span><h1>Good style.<br /><em>Good feeling.</em></h1></div>
      </div>
      <section className="story-content section-wrap">
        <div className="story-aside"><span className="signature-mark">M.</span><span className="eyebrow">Our point of view</span></div>
        <div className="story-body">
          <h2>For the things you carry—and the woman you are.</h2>
          <p>Bagged by Marlesi is an online handbag and accessories boutique with a simple belief: the right piece can make an ordinary day feel a little more special. We bring together handbags and thoughtful finishing touches for women who want style that feels like them.</p>
          <p>Our collection is curated with everyday life in mind—from the busy mornings to the lovely little plans that turn into something more. We’re proudly rooted in Nairobi, Kenya, and we believe getting dressed should feel joyful, personal, and entirely your own.</p>
          <Link to="/shop" className="button button-dark">Explore the collection <Icon name="arrow" size={17} /></Link>
        </div>
      </section>
      <section className="about-values">
        <div><span>01</span><h3>Thoughtfully chosen</h3><p>Pieces with character, picked for the way you actually live.</p></div>
        <div><span>02</span><h3>Everyday lovely</h3><p>Easy-to-love accessories for the everyday and the in-between.</p></div>
        <div><span>03</span><h3>Kenyan at heart</h3><p>A Nairobi boutique, bringing a little more joy to your wardrobe.</p></div>
      </section>
    </>
  )
}

function ContactPage() {
  const [values, setValues] = useState({ name: '', email: '', message: '' })
  const [notice, setNotice] = useState('')

  function submit(event) {
    event.preventDefault()
    const subject = encodeURIComponent(`A note for Bagged by Marlesi from ${values.name}`)
    const body = encodeURIComponent(`${values.message}\n\nFrom: ${values.name}\nEmail: ${values.email}`)
    window.location.href = `mailto:${CONTACT_EMAIL}?subject=${subject}&body=${body}`
    setNotice(CONTACT_EMAIL
      ? `Your email app should open with your message addressed to ${CONTACT_EMAIL}.`
      : 'Your email app should open with your message. Add the store email before sending.')
  }

  return (
    <section className="contact-page section-wrap">
      <div className="contact-copy">
        <PageIntro eyebrow="We’d love to hear from you" title="Say hello." copy="Questions about a piece, delivery, or just want to tell us what you love? Leave us a note." />
        <div className="contact-detail"><span className="contact-icon"><Icon name="pin" /></span><div><strong>Our location</strong><span>Downtown Nairobi, Kenya</span></div></div>
        <a className="contact-detail contact-detail-link" href="tel:0700504297" aria-label="Call Bagged by Marlesi at 0700504297"><span className="contact-icon"><Icon name="phone" /></span><div><strong>Call us</strong><span>0700504297</span></div></a>
        <a className="contact-detail contact-detail-link" href="https://wa.me/254700504297" target="_blank" rel="noopener noreferrer" aria-label="Chat with Bagged by Marlesi on WhatsApp"><span className="contact-icon"><Icon name="whatsapp" /></span><div><strong>WhatsApp</strong><span>0700504297</span></div></a>
        <a className="contact-detail contact-detail-link" href={INSTAGRAM_URL} target="_blank" rel="noopener noreferrer" aria-label="Visit Bagged by Marlesi on Instagram"><span className="contact-icon"><Icon name="instagram" /></span><div><strong>Instagram</strong><span>@_marlesi</span></div></a>
        {CONTACT_EMAIL && <div className="contact-detail"><span className="contact-icon">✉</span><div><strong>Email</strong><a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a></div></div>}
        {!CONTACT_EMAIL && <p className="contact-config-note">Email is not available yet. Please call or message us using the contact links above.</p>}
      </div>
      {CONTACT_EMAIL ? (
        <form className="contact-form" onSubmit={submit}>
          <span className="eyebrow">Leave us a note</span>
          <h2>We’re listening.</h2>
          <Alert kind="success">{notice}</Alert>
          <label>Your name<input required value={values.name} onChange={(event) => setValues({ ...values, name: event.target.value })} autoComplete="name" /></label>
          <label>Email address<input required type="email" value={values.email} onChange={(event) => setValues({ ...values, email: event.target.value })} autoComplete="email" /></label>
          <label>Your message<textarea required rows="5" value={values.message} onChange={(event) => setValues({ ...values, message: event.target.value })} /></label>
          <button type="submit" className="button button-dark">Open your email app <Icon name="arrow" size={17} /></button>
          <p className="form-hint">Your email app will open with the boutique’s address and your message. Review it before sending.</p>
        </form>
      ) : (
        <div className="contact-form contact-fallback">
          <span className="eyebrow">Reach us directly</span>
          <h2>We’re listening.</h2>
          <p>For questions about a bag or your order, message us on WhatsApp and we’ll be happy to help.</p>
          <a className="button button-dark" href="https://wa.me/254700504297" target="_blank" rel="noopener noreferrer" aria-label="Chat with Bagged by Marlesi on WhatsApp">Chat on WhatsApp <Icon name="whatsapp" size={19} /></a>
        </div>
      )}
    </section>
  )
}

export default function InfoPages({ page }) {
  return page === 'about' ? <AboutPage /> : <ContactPage />
}
