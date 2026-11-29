import { Bell, ChevronDown, Menu } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { useLocation, useNavigate } from "react-router-dom"
import { useAuth } from "../../context/AuthContext"

const titles = {
  "/dashboard": [
    "Dashboard",
    "Explore the latest cosmetics trends across Asia",
  ],
  "/trends": [
    "Trend Analysis",
    "Explore product momentum, markets, and related searches",
  ],
  "/comparison": [
    "Market Comparison",
    "See which countries are interested in your product",
  ],
  "/reports": [
    "Reports & Business Insights",
    "Generate reports and evaluate business opportunities",
  ],
}

export default function Navbar({ onMenu }) {
  const location = useLocation()
  const navigate = useNavigate()
  const { isDemo, user, logout } = useAuth()
  const [menu, setMenu] = useState("")
  const menuRef = useRef(null)
  const [title, subtitle] = titles[location.pathname] || [
    "BeautyTrend",
    "Beauty market intelligence",
  ]
  const displayName = user?.name || user?.email || "Account"
  const initials = displayName.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase()

  useEffect(() => setMenu(""), [location.pathname])
  useEffect(() => {
    const close = (event) => {
      if (!menuRef.current?.contains(event.target)) setMenu("")
    }
    const escape = (event) => event.key === "Escape" && setMenu("")
    document.addEventListener("pointerdown", close)
    document.addEventListener("keydown", escape)
    return () => {
      document.removeEventListener("pointerdown", close)
      document.removeEventListener("keydown", escape)
    }
  }, [])

  return (
    <header className="navbar">
      <div className="navbar__title">
        <button
          className="icon-button navbar__menu"
          onClick={onMenu}
          aria-label="Open navigation"
        >
          <Menu size={21} />
        </button>
        <div>
          <span>BeautyTrend intelligence</span>
          <h1>{title}</h1>
          <p>{subtitle}</p>
        </div>
      </div>
      <div className="navbar__actions" ref={menuRef}>
        <button
          className="icon-button notification-button"
          onClick={() =>
            setMenu(menu === "notifications" ? "" : "notifications")
          }
          aria-label="Notifications"
        >
          <Bell size={19} />
          <i />
        </button>
        <button
          className="profile-button"
          onClick={() => setMenu(menu === "profile" ? "" : "profile")}
        >
          <span>{isDemo ? "DE" : initials}</span>
          <div>
            <strong>{isDemo ? "Demo User" : displayName}</strong>
            <small>{isDemo ? "Preview mode" : user?.email || "Member"}</small>
          </div>
          <ChevronDown size={14} />
        </button>
        {menu === "notifications" && (
          <div className="navbar-popover navbar-popover--notifications">
            <strong>Latest signals</strong>
            <p>Centella Serum interest increased in Cambodia.</p>
            <p>Your business report is ready.</p>
          </div>
        )}
        {menu === "profile" && (
          <div className="navbar-popover">
            <strong>{isDemo ? "Demo User" : displayName}</strong>
            <span>
              {isDemo ? "Interactive preview" : user?.email || "Member account"}
            </span>
            <button
              onClick={() => {
                logout()
                navigate("/")
              }}
            >
              {isDemo ? "Exit demo" : "Log out"}
            </button>
          </div>
        )}
      </div>
    </header>
  )
}
