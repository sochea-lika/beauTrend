import {
  ArrowDownRight,
  ArrowUpRight,
  ChevronDown,
  ChevronRight,
  FileText,
  Minus,
  MapPin,
  Search,
  Sparkles,
  X,
} from "lucide-react"
import { useEffect, useMemo, useRef, useState } from "react"
import { useLocation, useNavigate } from "react-router-dom"
import DataDisclaimer from "../components/common/DataDisclaimer"
import ProductBrowserModal from "../components/dashboard/ProductBrowserModal"
import { formatTrendChange } from "../data/beautyTrends"
import { useAuth } from "../context/AuthContext"
import { apiGet, formatNumber } from "../services/api"
import { addReportDraftProduct } from "../services/reportDraft"

function Sparkline({ values, direction, large = false }) {
  const width = large ? 520 : 126
  const height = large ? 160 : 44
  const padding = large ? 8 : 3
  const min = Math.min(...values) - 4
  const max = Math.max(...values) + 4
  const points = values
    .map((value, index) => {
      const x = padding + (index / (values.length - 1)) * (width - padding * 2)
      const y =
        height -
        padding -
        ((value - min) / (max - min || 1)) * (height - padding * 2)
      return `${x},${y}`
    })
    .join(" ")

  return (
    <svg
      className={`trend-sparkline trend-sparkline--${direction}`}
      viewBox={`0 0 ${width} ${height}`}
      aria-hidden="true"
      preserveAspectRatio="none"
    >
      <polyline points={points} fill="none" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

function SignalCard({ trend, onOpen }) {
  const ChangeIcon = trend.signal === "rising"
    ? ArrowUpRight
    : trend.signal === "cooling" ? ArrowDownRight : Minus
  const changeDescription = trend.signal === "rising"
    ? "more units than last month"
    : trend.signal === "cooling" ? "fewer units than last month" : trend.change
  return (
    <button
      className="signal-card"
      onClick={(event) => onOpen(trend, event.currentTarget)}
      aria-label={`${trend.name}. ${formatTrendChange(trend)} Open details.`}
    >
      <div className="signal-card__copy">
        <span>{trend.category}</span>
        <strong>{trend.name}</strong>
        <small>
          <MapPin size={11} /> {trend.market} · {formatNumber(trend.unitsSold)} units sold
        </small>
      </div>
      <Sparkline values={trend.history} direction={trend.signal} />
      <div className={`signal-change signal-change--${trend.signal}`}>
        <ChangeIcon size={16} />
        <strong>{trend.change}</strong>
        <small>
          {changeDescription}
        </small>
      </div>
      <span className="signal-card__open" aria-hidden="true">
        <ChevronRight size={17} />
      </span>
    </button>
  )
}

function SignalPanel({ direction, title, description, trends, onViewAll, onOpen }) {
  const rising = direction === "rising"
  const Icon = rising ? Sparkles : ArrowDownRight
  const visible = trends.slice(0, 4)

  return (
    <section className={`signal-panel signal-panel--${direction}`}>
      <header>
        <div className="signal-panel__icon">
          <Icon size={21} />
        </div>
        <div>
          <span>{rising ? "Ranked by sales" : "Monthly change"}</span>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        <b>{trends.length} products</b>
      </header>
      <div className="signal-list">
        {visible.map((trend) => (
          <SignalCard key={trend.id} trend={trend} onOpen={onOpen} />
        ))}
      </div>
      {trends.length > 4 && (
        <button className="signal-panel__more" onClick={onViewAll}>
          View all {trends.length} products
          <ChevronRight size={15} />
        </button>
      )}
    </section>
  )
}

function TrendModal({ trend, onClose, onCreateReport }) {
  const closeRef = useRef(null)

  useEffect(() => {
    if (!trend) return undefined
    const onKeyDown = (event) => event.key === "Escape" && onClose()
    document.addEventListener("keydown", onKeyDown)
    document.body.style.overflow = "hidden"
    closeRef.current?.focus()
    return () => {
      document.removeEventListener("keydown", onKeyDown)
      document.body.style.overflow = ""
    }
  }, [trend, onClose])

  if (!trend) return null
  const rising = trend.signal === "rising"
  const cooling = trend.signal === "cooling"
  const ChangeIcon = rising ? ArrowUpRight : cooling ? ArrowDownRight : Minus
  const changeTitle = rising ? "Units sold increased" : cooling ? "Units sold decreased" : trend.change

  return (
    <div className="trend-modal-backdrop" onMouseDown={onClose}>
      <section
        className="trend-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="trend-modal-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <span className="eyebrow-label">
              {trend.category} · Product trend
            </span>
            <h2 id="trend-modal-title">{trend.name}</h2>
          </div>
          <button
            ref={closeRef}
            className="icon-button"
            onClick={onClose}
            aria-label="Close trend details"
          >
            <X size={19} />
          </button>
        </header>
        <div className="trend-modal__summary">
          <div
            className={`trend-modal__metric trend-modal__metric--${trend.signal}`}
          >
            <ChangeIcon size={22} />
            <strong>{trend.change}</strong>
            <span>{changeTitle}</span>
            <small>{formatTrendChange(trend)}</small>
          </div>
          <div>
            <span>Sales score</span>
            <strong>{trend.score}/100</strong>
            <small>Compared with the other countries shown</small>
          </div>
          <div>
            <span>Country with most units sold</span>
            <strong>{trend.market}</strong>
            <small>in this dataset</small>
          </div>
        </div>
        <div className="trend-modal__chart">
          <div>
            <span className="eyebrow-label">Last 9 months</span>
            <strong>Recorded sales over time</strong>
          </div>
          <Sparkline values={trend.history} direction={trend.signal} large />
        </div>
        <div className="trend-modal__grid">
          <div>
            <h3>
              {cooling ? "Countries with fewer units sold" : "Country comparison"}
            </h3>
            {[...(trend.countryGrowth || [])]
              .sort((a, b) => (b.growth ?? -Infinity) - (a.growth ?? -Infinity))
              .map(({ country, score, growth, change }) => (
                <div className="market-score" key={country}>
                  <span>{country}</span>
                  <i>
                    <b style={{ width: `${score}%` }} />
                  </i>
                  <strong>
                    {growth == null ? change : `${growth > 0 ? "+" : ""}${growth}%`}
                  </strong>
                </div>
              ))}
            <small className="market-score-note">
              Bars compare recorded units; percentages show the change from the previous month.
            </small>
          </div>
          <aside>
            <Sparkles size={19} />
            <h3>Why this trend matters</h3>
            <p>{trend.whyItMatters}</p>
            <div className="cambodia-modal-opportunity">
              <strong>For Cambodian sellers</strong>
              <p>{trend.cambodiaOpportunity}</p>
            </div>
            <small>
              Validate local demand, pricing, competition, regulations, and
              customer fit before making a stocking decision.
            </small>
          </aside>
        </div>
        <button
          className="button button--primary"
          onClick={() => onCreateReport(trend)}
        >
          <FileText size={16} /> Add to report
        </button>
      </section>
    </div>
  )
}

export default function DashboardPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isDemo } = useAuth()
  const [category, setCategory] = useState("All trends")
  const [categorySearch, setCategorySearch] = useState("")
  const [categoryMenuOpen, setCategoryMenuOpen] = useState(false)
  const [query, setQuery] = useState("")
  const [selectedTrend, setSelectedTrend] = useState(null)
  const triggerRef = useRef(null)
  const [browserMode, setBrowserMode] = useState(null)
  const [hiddenIds, setHiddenIds] = useState(() => new Set())
  const [cosmeticTrends, setCosmeticTrends] = useState([])
  const [categoryRows, setCategoryRows] = useState([])
  const [trendTotal, setTrendTotal] = useState(0)
  const [sampleDataUpdated, setSampleDataUpdated] = useState("Loading…")

  useEffect(() => {
    if (location.state?.query) setQuery(location.state.query)
  }, [location.state])

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      apiGet("/api/categories", {}, { signal: controller.signal }),
      apiGet("/api/countries", {}, { signal: controller.signal }),
    ]).then(([categories, countries]) => {
      setCategoryRows(categories || [])
      const lastDate = (countries || []).map((item) => item.date_to).filter(Boolean).sort().at(-1)
      if (lastDate) setSampleDataUpdated(lastDate)
    }).catch((error) => {
      if (error.name !== "AbortError") console.error("Failed to load dashboard filters", error)
    })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => {
      apiGet("/api/trends", { category: category === "All trends" ? "" : category, search: query, limit: 1000 }, { signal: controller.signal })
        .then((trendResult) => {
          setCosmeticTrends(trendResult.trends || [])
          setTrendTotal(trendResult.count || 0)
        }).catch((error) => {
          if (error.name !== "AbortError") console.error("Failed to load dashboard trends", error)
        })
    }, 250)
    return () => { clearTimeout(timer); controller.abort() }
  }, [category, query])
  const trendCategories = ["All trends", ...categoryRows.map((item) => item.category)]
  const visibleCategories = trendCategories.slice(0, 9)
  const overflowCategories = trendCategories.slice(9).filter((item) => item.toLowerCase().includes(categorySearch.trim().toLowerCase()))
  const categoryCounts = new Map(categoryRows.map((item) => [item.category, item.products]))
  const filtered = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase()
    return cosmeticTrends.filter(
      (trend) =>
        (category === "All trends" || trend.category === category) &&
        (!normalizedQuery ||
          trend.name.toLowerCase().includes(normalizedQuery) ||
          trend.category.toLowerCase().includes(normalizedQuery) ||
          trend.market.toLowerCase().includes(normalizedQuery) ||
          trend.country.toLowerCase().includes(normalizedQuery)),
    )
  }, [category, query, cosmeticTrends])

  const popularAll = [...filtered].sort((a, b) =>
    Number(b.unitsSold || 0) - Number(a.unitsSold || 0) || a.name.localeCompare(b.name),
  )
  const coolingAll = popularAll.filter((trend) => trend.signal === "cooling")
  const popular = popularAll.filter((trend) => !hiddenIds.has(trend.id))
  const cooling = coolingAll.filter((trend) => !hiddenIds.has(trend.id))
  const cambodiaTrends = categoryRows.slice(0, 4)
    .map((item) => popular.find((trend) => trend.category === item.category))
    .filter(Boolean)
  const openTrend = (trend, trigger) => {
    triggerRef.current = trigger
    setSelectedTrend(trend)
  }

  const closeTrend = () => {
    setSelectedTrend(null)
    requestAnimationFrame(() => triggerRef.current?.focus())
  }

  const selectCategory = (nextCategory) => {
    setCategory(nextCategory)
    setBrowserMode(null)
  }

  return (
    <div className="page-stack trend-dashboard">
      <section className="trend-dashboard__intro">
        <div>
          <span className="eyebrow-label">Beauty product trends</span>
          <h2>See which beauty products have the highest recorded sales.</h2>
          <p>
            Browse recorded beauty product sales across four countries. Use the results to decide what you may want to explore with customers in Cambodia.
          </p>
        </div>
        <span className="trend-dashboard__updated">
          <i />
          <span>
            <strong>Dataset records</strong>
            Last updated: {sampleDataUpdated}
          </span>
        </span>
      </section>

      <section className="trend-controls" aria-label="Trend filters">
        {/* <label className="trend-search">
          <Search size={18} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search a trend, ingredient or market"
          />
          {query && (
            <button onClick={() => setQuery("")} aria-label="Clear search">
              <X size={15} />
            </button>
          )}
        </label> */}
        <div className="trend-category-picker">
          <div className="trend-tabs" role="tablist" aria-label="Trend categories">
            {visibleCategories.map((item) => (
              <button
                key={item}
                role="tab"
                aria-selected={category === item}
                className={category === item ? "active" : ""}
                onClick={() => selectCategory(item)}
              >
                {item}
                <span>{item === "All trends" ? trendTotal : categoryCounts.get(item) || 0}</span>
              </button>
            ))}
          </div>
          {trendCategories.length > 9 && (
            <div className="trend-category-more">
              <button
                className={`trend-category-more__toggle ${overflowCategories.includes(category) ? "active" : ""}`}
                type="button"
                aria-label="Search and choose another category"
                aria-expanded={categoryMenuOpen}
                onClick={() => setCategoryMenuOpen((open) => !open)}
              >
                <ChevronDown size={17} />
              </button>
              {categoryMenuOpen && (
                <div className="trend-category-menu" role="dialog" aria-label="More categories">
                  <label className="trend-category-menu__search">
                    <Search size={15} />
                    <input
                      autoFocus
                      value={categorySearch}
                      onChange={(event) => setCategorySearch(event.target.value)}
                      placeholder="Search categories"
                    />
                  </label>
                  <div className="trend-category-menu__list" role="listbox" aria-label="More trend categories">
                    {overflowCategories.length ? overflowCategories.map((item) => (
                      <button
                        key={item}
                        type="button"
                        role="option"
                        aria-selected={category === item}
                        className={category === item ? "active" : ""}
                        onClick={() => {
                          selectCategory(item)
                          setCategoryMenuOpen(false)
                          setCategorySearch("")
                        }}
                      >
                        {item}<span>{categoryCounts.get(item) || 0}</span>
                      </button>
                    )) : <p>No matching categories</p>}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </section>

      {popular.length || cooling.length ? (
        <div className="signal-grid">
          <SignalPanel
            direction="rising"
            title="Most popular products"
            description="Ranked by recorded units sold."
            trends={popular}
            onViewAll={() => setBrowserMode("rising")}
            onOpen={openTrend}
          />
          <SignalPanel
            direction="cooling"
            title="Products with fewer sales"
            description="These products had fewer units sold than in the previous month."
            trends={cooling}
            onViewAll={() => setBrowserMode("cooling")}
            onOpen={openTrend}
          />
        </div>
      ) : (
        <section className="trend-empty surface">
          <Search size={25} />
          <h2>{hiddenIds.size ? "All products are hidden" : "No matching products found"}</h2>
          <p>
            {hiddenIds.size
              ? "Restore them from the product list to see them on this dashboard again."
              : "Try a broader search or choose another category."}
          </p>
          <button
            className="button button--outline"
            onClick={() => {
              if (hiddenIds.size) {
                setHiddenIds(new Set())
              } else {
                setQuery("")
                setCategory("All trends")
              }
            }}
          >
            {hiddenIds.size ? "Restore hidden products" : "Clear filters"}
          </button>
        </section>
      )}

      <section className="market-discovery surface">
        <div className="section-heading">
          <div>
            <span className="eyebrow-label">Ideas for Cambodia</span>
            <h2>Beauty products Cambodian customers may like.</h2>
            <p>
              A few popular products in the dataset. Check local demand with Cambodian customers.
            </p>
          </div>
        </div>
        <div className="cambodia-opportunity-grid">
          {cambodiaTrends.map((trend, index) => (
            <button
              key={trend.id}
              onClick={(event) => openTrend(trend, event.currentTarget)}
              aria-label={`${trend.name}. ${formatTrendChange(trend)} Open details.`}
            >
              <span>0{index + 1}</span>
              <div>
                <small>
                  {trend.category} · Most units sold in {trend.market}
                </small>
                <strong>{trend.name}</strong>
                <p>{trend.cambodiaOpportunity}</p>
              </div>
              <b>{trend.change}</b>
              <ChevronRight size={17} />
            </button>
          ))}
        </div>
      </section>

      <DataDisclaimer>
        The dashboard summarizes sales records available in the dataset. Past sales do not guarantee future demand.
      </DataDisclaimer>
      <ProductBrowserModal
        mode={browserMode}
        trends={browserMode === "cooling" ? cooling : popular}
        hiddenCount={hiddenIds.size}
        detailOpen={Boolean(selectedTrend)}
        onClose={() => setBrowserMode(null)}
        onOpenTrend={openTrend}
        onHide={(trend) => setHiddenIds((current) => new Set(current).add(trend.id))}
        onRestoreAll={() => setHiddenIds(new Set())}
      />
      <TrendModal
        trend={selectedTrend}
        onClose={closeTrend}
        onCreateReport={async (trend) => {
          try {
            const reportDraft = await addReportDraftProduct({
            name: trend.name,
            category: trend.category,
            sourceCountry: trend.country,
            }, { isDemo })
            navigate("/reports", { state: { reportDraft } })
          } catch (error) {
            console.error("Could not save this product to your report", error)
            window.alert(error.message || "Could not add this product to your report.")
          }
        }}
      />
    </div>
  )
}






