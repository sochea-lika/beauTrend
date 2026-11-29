import { Navigate, useLocation } from "react-router-dom"
import { useAuth } from "../../context/AuthContext"

export default function ProtectedRoute({ children }) {
  const { sessionMode, authLoading } = useAuth()
  const location = useLocation()
  if (authLoading) {
    return (
      <div className="route-loading" role="status">
        <span />
        Checking your account…
      </div>
    )
  }
  if (!sessionMode)
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}
