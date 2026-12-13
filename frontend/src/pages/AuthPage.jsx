import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useStore } from '../context/store'
import { Alert, ProductImage } from '../components/Primitives'

export default function AuthPage({ mode }) {
  const isRegister = mode === 'register'
  const { login, register, token } = useStore()
  const navigate = useNavigate()
  const location = useLocation()
  const destination = location.state?.from?.pathname || '/shop'
  const [values, setValues] = useState({ name: '', email: '', phone: '', password: '', confirm: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (token) return <Navigate to={destination} replace />

  function update(event) {
    setValues({ ...values, [event.target.name]: event.target.value })
  }

  async function submit(event) {
    event.preventDefault()
    setError('')
    if (isRegister && values.password !== values.confirm) {
      setError('Those passwords don’t match yet.')
      return
    }
    if (isRegister && values.password.length < 6) {
      setError('Please choose a password with at least 6 characters.')
      return
    }
    setBusy(true)
    try {
      if (isRegister) {
        const parts = values.name.trim().split(/\s+/)
        const firstName = parts.shift() || ''
        await register({
          username: values.email.trim(),
          email: values.email.trim(),
          first_name: firstName,
          last_name: parts.join(' '),
          password: values.password,
          password_confirm: values.confirm,
        })
        localStorage.setItem('bbm_customer_phone', values.phone.trim())
      } else {
        await login({ username: values.email.trim(), password: values.password })
      }
      navigate(destination, { replace: true })
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-page">
      <div className="auth-art">
        <ProductImage src="https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=1200&q=85" alt="A handbag styled for everyday elegance" />
        <div className="auth-art-note"><span className="signature-mark">M.</span><p>A little lovely<br />goes a long way.</p></div>
      </div>
      <div className="auth-panel">
        <span className="eyebrow">{isRegister ? 'Your story starts here' : 'Lovely to see you again'}</span>
        <h1>{isRegister ? 'Join the Marlesi girls.' : 'Welcome back.'}</h1>
        <p className="auth-intro">{isRegister ? 'Create an account to keep your favourites close and checkout a little quicker.' : 'Sign in to pick up right where you left off.'}</p>
        <Alert>{error}</Alert>
        <form className="form-stack" onSubmit={submit}>
          {isRegister && <label>Full name<input name="name" value={values.name} onChange={update} autoComplete="name" required /></label>}
          <label>Email address<input name="email" type="email" value={values.email} onChange={update} autoComplete="email" required /></label>
          {isRegister && <label>Phone number<input name="phone" type="tel" value={values.phone} onChange={update} autoComplete="tel" placeholder="+254 7…" required /><small>We’ll use this for delivery details. The current account API doesn’t save phone numbers.</small></label>}
          <label>Password<input name="password" type="password" value={values.password} onChange={update} autoComplete={isRegister ? 'new-password' : 'current-password'} minLength={isRegister ? 6 : undefined} required /></label>
          {isRegister && <label>Confirm password<input name="confirm" type="password" value={values.confirm} onChange={update} autoComplete="new-password" minLength="6" required /></label>}
          <button type="submit" className="button button-dark auth-submit" disabled={busy}>{busy ? 'One moment…' : isRegister ? 'Create my account' : 'Sign in'}</button>
        </form>
        <p className="auth-switch">{isRegister ? 'Already part of the family?' : 'New to the boutique?'} <Link to={isRegister ? '/login' : '/register'}>{isRegister ? 'Sign in' : 'Create an account'}</Link></p>
      </div>
    </section>
  )
}
