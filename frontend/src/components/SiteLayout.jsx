import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useStore } from '../context/store'
import Icon from './Icons'
import { Alert } from './Primitives'

function Navbar() {
  const { cartCount, user, logout } = useStore()
  const [menuOpen, setMenuOpen] = useState(false)
  const [logoutError, setLogoutError] = useState('')
  const navigate = useNavigate()

  async function handleLogout() {
    try {
      await logout()
      setMenuOpen(false)
      navigate('/')
    } catch (error) {
      setLogoutError(error.message)
    }
  }

  const closeMenu = () => setMenuOpen(false)

  return (
    <>
      <div className="announcement">A little luxury for every day <span>— thoughtfully curated in Nairobi</span></div>
      <header className="site-header">
        <button className="mobile-menu-toggle" onClick={() => setMenuOpen(!menuOpen)} aria-label={menuOpen ? 'Close menu' : 'Open menu'}>
          <Icon name={menuOpen ? 'close' : 'menu'} />
        </button>
        <Link to="/" className="brand-lockup" onClick={closeMenu}>
          <span className="brand-symbol">M</span>
          <span className="brand-name">BAGGED <span>BY MARLESI</span></span>
        </Link>
        <nav className={`main-nav ${menuOpen ? 'nav-open' : ''}`} aria-label="Main navigation">
          <NavLink to="/" end onClick={closeMenu}>Home</NavLink>
          <NavLink to="/shop" onClick={closeMenu}>Shop</NavLink>
          <NavLink to="/about" onClick={closeMenu}>Our story</NavLink>
          <NavLink to="/contact" onClick={closeMenu}>Contact</NavLink>
        </nav>
        <div className="header-actions">
          <Link to="/shop" className="header-icon" aria-label="Search products"><Icon name="search" /></Link>
          {user
            ? <button type="button" className="account-link" onClick={handleLogout}>Sign out</button>
            : <Link to="/login" className="account-link">Sign in</Link>}
          <Link to="/cart" className="header-icon bag-link" aria-label={`Shopping bag, ${cartCount} items`}>
            <Icon name="bag" />
            <span className="bag-count">{cartCount}</span>
          </Link>
        </div>
      </header>
      {logoutError && <div className="site-message"><Alert>{logoutError}</Alert></div>}
    </>
  )
}

function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-main">
        <div className="footer-brand">
          <Link to="/" className="brand-lockup">
            <span className="brand-symbol">M</span>
            <span className="brand-name">BAGGED <span>BY MARLESI</span></span>
          </Link>
          <p>Thoughtful accessories for the woman who carries her own story.</p>
        </div>
        <div className="footer-column">
          <h3>Explore</h3>
          <Link to="/shop">Shop all</Link>
          <Link to="/about">Our story</Link>
          <Link to="/contact">Get in touch</Link>
        </div>
        <div className="footer-column">
          <h3>We’re here for you</h3>
          <p>Downtown Nairobi, Kenya.</p>
          <p>Call or message us on 0700504297.</p>
          <Link to="/contact" className="footer-contact">Send us a message <Icon name="arrow" size={15} /></Link>
        </div>
        <div className="footer-note">
          <span className="eyebrow">A note from Marlesi</span>
          <p>“Style is how you tell your story without saying a word.”</p>
          <div className="footer-social-links" aria-label="Contact Bagged by Marlesi">
            <a className="footer-social-link" href="tel:0700504297" aria-label="Call Bagged by Marlesi at 0700504297"><Icon name="phone" size={19} /></a>
            <a className="footer-social-link" href="https://wa.me/254700504297" target="_blank" rel="noopener noreferrer" aria-label="Chat with Bagged by Marlesi on WhatsApp"><Icon name="whatsapp" size={19} /></a>
            <a className="footer-social-link" href="https://www.instagram.com/_marlesi/" target="_blank" rel="noopener noreferrer" aria-label="Visit Bagged by Marlesi on Instagram"><Icon name="instagram" size={19} /></a>
          </div>
        </div>
      </div>
      <div className="footer-bottom">
        <span>© {new Date().getFullYear()} Bagged by Marlesi</span>
        <span>Designed for your every day, Nairobi, Kenya</span>
      </div>
    </footer>
  )
}

export default function SiteLayout() {
  return (
    <>
      <Navbar />
      <main className="site-main"><Outlet /></main>
      <Footer />
    </>
  )
}
