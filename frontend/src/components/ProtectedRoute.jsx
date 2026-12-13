import { Navigate, useLocation } from 'react-router-dom'
import { useStore } from '../context/store'

export default function ProtectedRoute({ children }) {
  const { token, cartLoading } = useStore()
  const location = useLocation()
  if (!token) return <Navigate to="/login" replace state={{ from: location }} />
  if (cartLoading) return <div className="protected-loading">Preparing your account…</div>
  return children
}
