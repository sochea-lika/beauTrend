import { createContext, useContext, useEffect, useMemo, useState } from "react"
import { apiGet, apiPost } from "../services/api"

const SESSION_KEY = "beautytrend_session"
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [sessionMode, setSessionMode] = useState(
    () => localStorage.getItem(SESSION_KEY) === "demo" ? "demo" : "",
  )
  const [user, setUser] = useState(null)
  const [authLoading, setAuthLoading] = useState(
    () => localStorage.getItem(SESSION_KEY) !== "demo",
  )

  useEffect(() => {
    if (sessionMode === "demo") return
    let active = true
    apiGet("/api/auth/me")
      .then((result) => {
        if (!active) return
        setUser(result.user)
        setSessionMode("authenticated")
      })
      .catch(() => {
        if (!active) return
        setUser(null)
        setSessionMode("")
      })
      .finally(() => { if (active) setAuthLoading(false) })
    return () => { active = false }
  }, [])

  const login = (nextUser) => {
    localStorage.removeItem(SESSION_KEY)
    setUser(nextUser)
    setSessionMode("authenticated")
    setAuthLoading(false)
  }

  const startDemo = () => {
    localStorage.setItem(SESSION_KEY, "demo")
    setUser(null)
    setSessionMode("demo")
    setAuthLoading(false)
  }

  const logout = () => {
    apiPost("/api/auth/logout").catch(() => {})
    localStorage.removeItem(SESSION_KEY)
    setUser(null)
    setSessionMode("")
  }

  const value = useMemo(
    () => ({
      sessionMode,
      user,
      authLoading,
      isAuthenticated: sessionMode === "authenticated",
      isDemo: sessionMode === "demo",
      login,
      startDemo,
      logout,
    }),
    [sessionMode, user, authLoading],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error("useAuth must be used within AuthProvider")
  return context
}
