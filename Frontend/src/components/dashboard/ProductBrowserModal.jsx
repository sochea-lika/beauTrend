import { ChevronRight, RotateCcw, Search, Trash2, X } from "lucide-react"
import { useEffect, useMemo, useRef, useState } from "react"
import { formatTrendChange } from "../../data/beautyTrends"
import { formatNumber } from "../../services/api"

const PAGE_SIZE = 50

export default function ProductBrowserModal({
  mode,
  trends,
  hiddenCount,
  detailOpen,
  onClose,
  onOpenTrend,
  onHide,
  onRestoreAll,
}) {
  const [search, setSearch] = useState("")
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE)
  const searchRef = useRef(null)
  const open = Boolean(mode)

  useEffect(() => {
    setSearch("")
    setVisibleCount(PAGE_SIZE)
  }, [mode])

  useEffect(() => {
    if (!open || detailOpen) return undefined
    const onKeyDown = (event) => {
      if (event.key === "Escape") onClose()
    }
    document.addEventListener("keydown", onKeyDown)
    document.body.style.overflow = "hidden"
    searchRef.current?.focus()
    return () => {
      document.removeEventListener("keydown", onKeyDown)
      document.body.style.overflow = ""
    }
  }, [open, detailOpen, onClose])

  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase()
    if (!needle) return trends
    return trends.filter((trend) =>
      [trend.name, trend.category, trend.market, trend.country]
        .some((value) => String(value || "").toLowerCase().includes(needle)),
    )
  }, [search, trends])

  if (!open) return null

  const title = mode === "cooling" ? "Products with fewer sales" : "Most popular products"
  const visible = filtered.slice(0, visibleCount)

  return (
    <div className="product-browser-backdrop" onMouseDown={onClose}>
      <section
        className="product-browser"
        role="dialog"
        aria-modal="true"
        aria-labelledby="product-browser-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <span className="eyebrow-label">Dashboard · All products</span>
            <h2 id="product-browser-title">{title}</h2>
            <p>
              {formatNumber(filtered.length)} products shown. Search to find one quickly, or open a product for details.
            </p>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close product list">
            <X size={19} />
          </button>
        </header>

        <label className="product-browser__search">
          <Search size={17} />
          <input
            ref={searchRef}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setVisibleCount(PAGE_SIZE)
            }}
            placeholder="Search products, categories or countries"
          />
          {search && (
            <button type="button" onClick={() => setSearch("")} aria-label="Clear search">
              <X size={15} />
            </button>
          )}
        </label>

        <div className="product-browser__list">
          {visible.length ? (
            visible.map((trend) => (
              <div className="product-browser__row" key={trend.id}>
                <button
                  type="button"
                  className="product-browser__open"
                  onClick={(event) => onOpenTrend(trend, event.currentTarget)}
                >
                  <span className="product-browser__copy">
                    <small>{trend.category} · {trend.market}</small>
                    <strong>{trend.name}</strong>
                    <span>
                      {formatNumber(trend.unitsSold)} units · {formatTrendChange(trend)}
                    </span>
                  </span>
                  <ChevronRight size={17} />
                </button>
                <button
                  type="button"
                  className="product-browser__hide"
                  onClick={() => onHide(trend)}
                  title="Hide from dashboard"
                  aria-label={`Hide ${trend.name} from dashboard`}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))
          ) : (
            <p className="product-browser__empty">No products match your search.</p>
          )}
          {visible.length < filtered.length && (
            <button
              type="button"
              className="product-browser__more"
              onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}
            >
              Show more ({formatNumber(filtered.length - visible.length)} remaining)
            </button>
          )}
        </div>

        <footer>
          <span>
            {hiddenCount ? `${hiddenCount} hidden from this dashboard visit` : "Nothing hidden"}
          </span>
          <div className="product-browser__actions">
            <button
              type="button"
              className="button button--outline"
              onClick={onRestoreAll}
              disabled={!hiddenCount}
            >
              <RotateCcw size={15} /> Restore all
            </button>
            <button type="button" className="button button--primary" onClick={onClose}>
              Back to dashboard
            </button>
          </div>
        </footer>
      </section>
    </div>
  )
}
