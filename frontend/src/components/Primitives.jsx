import { useState } from 'react'

export function Button({ children, variant = 'dark', className = '', ...props }) {
  return (
    <button className={`button button-${variant} ${className}`} {...props}>
      {children}
    </button>
  )
}

export function ProductImage({ src, alt, className = '' }) {
  const [failed, setFailed] = useState(false)
  if (!src || failed) {
    return (
      <div className={`image-fallback ${className}`} role="img" aria-label={alt}>
        <span className="fallback-mark">BBM</span>
        <span>Made to carry you</span>
      </div>
    )
  }
  return <img className={className} src={src} alt={alt} onError={() => setFailed(true)} loading="lazy" />
}

export function Loading({ label = 'Loading your boutique…' }) {
  return <div className="loading-state"><span className="spinner" />{label}</div>
}

export function Alert({ children, kind = 'error' }) {
  if (!children) return null
  return <div className={`alert alert-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>{children}</div>
}

export function PageIntro({ eyebrow, title, copy }) {
  return (
    <div className="page-intro">
      {eyebrow && <span className="eyebrow">{eyebrow}</span>}
      <h1>{title}</h1>
      {copy && <p>{copy}</p>}
    </div>
  )
}
