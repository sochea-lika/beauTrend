import { X } from "lucide-react"
import { useEffect, useRef } from "react"
import Logo from "../common/Logo"

const colors = ["#3b1f3a", "#c47c68", "#597b70", "#a47b42", "#7b658f"]

function ProductTrendChart({ products }) {
  const width = 680
  const height = 130
  const padding = 8
  const pointsFor = (values = []) => values.map((value, index) => {
    const x = padding + (index / Math.max(1, values.length - 1)) * (width - padding * 2)
    const y = height - padding - (Number(value || 0) / 100) * (height - padding * 2)
    return `${x},${y}`
  }).join(" ")

  return (
    <div className="report-trend-chart report-trend-chart--compact" role="img" aria-label="Selected products' normalized monthly sales">
      <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
        {[25, 50, 75].map((value) => (
          <line key={value} x1="0" x2={width} y1={height - (value / 100) * height} y2={height - (value / 100) * height} />
        ))}
        {products.map((product, index) => (
          <polyline key={product.id} points={pointsFor(product.history)} style={{ stroke: colors[index % colors.length] }} />
        ))}
      </svg>
      <div>
        {products.map((product, index) => (
          <span key={product.id}><i style={{ background: colors[index % colors.length] }} />{product.name}</span>
        ))}
      </div>
    </div>
  )
}

function growthText(product) {
  return product.growth == null
    ? product.trendStatus
    : `${product.growth > 0 ? "+" : ""}${product.growth}%`
}

export default function SinglePageReportPreview({ report, onClose }) {
  const { products, country, reportType, generatedAt, reportPeriod } = report
  const closeRef = useRef(null)
  const ranked = [...products].sort((a, b) => Number(b.units_sold || 0) - Number(a.units_sold || 0))
  const top = ranked[0]
  const markets = top?.marketRows || []

  useEffect(() => {
    closeRef.current?.focus()
    document.body.style.overflow = "hidden"
    const escape = (event) => event.key === "Escape" && onClose()
    document.addEventListener("keydown", escape)
    return () => {
      document.removeEventListener("keydown", escape)
      document.body.style.overflow = ""
    }
  }, [onClose])

  if (!top) return null

  return (
    <div className="report-overlay" role="dialog" aria-modal="true" aria-label="One-page beauty market report">
      <div className="report-preview report-preview--single">
        <header>
          <Logo />
          <button ref={closeRef} className="icon-button" onClick={onClose} aria-label="Close report"><X size={20} /></button>
        </header>
        <main>
          <article className="report-page report-page--single">
            <div className="report-single-heading">
              <div>
                <span className="eyebrow-label">One-page summary</span>
                <h1>{reportType}</h1>
                <p>{country} target market · Dataset through {reportPeriod.replace("Dataset through ", "")}</p>
              </div>
              <span className="report-single-date">Created {generatedAt}</span>
            </div>

            <div className="report-meta report-meta--single">
              <span>Products selected<b>{products.length}</b></span>
              <span>Product categories<b>{[...new Set(products.map((item) => item.category))].join(", ")}</b></span>
              <span>Top recorded seller<b>{top.name}</b></span>
            </div>

            <section className="report-single-section">
              <h2>Selected products</h2>
              <div className="report-single-table">
                <div className="report-single-row report-single-row--head"><span>Product</span><span>Category · Country</span><span>Units sold</span><span>Monthly change</span><span>Average price</span></div>
                {ranked.map((product) => (
                  <div className="report-single-row" key={product.id}>
                    <strong>{product.name}</strong>
                    <span>{product.category} · {product.origin}</span>
                    <span>{Number(product.units_sold || 0).toLocaleString()}</span>
                    <span>{growthText(product)}</span>
                    <span>{product.price}</span>
                  </div>
                ))}
              </div>
            </section>

            <div className="report-single-columns">
              <section className="report-single-section">
                <h2>Sales over time</h2>
                <p>Each line is scaled to that product's highest month.</p>
                <ProductTrendChart products={products} />
              </section>
              <section className="report-single-section">
                <h2>{top.name} by country</h2>
                <p>Units recorded in the recent comparison period.</p>
                <div className="report-single-markets">
                  {[...markets].sort((a, b) => Number(b.units_sold || 0) - Number(a.units_sold || 0)).map((market) => (
                    <div key={market.name}>
                      <span>{market.name}</span>
                      <i><b style={{ width: `${market.score}%` }} /></i>
                      <strong>{Number(market.units_sold || 0).toLocaleString()}</strong>
                    </div>
                  ))}
                  {!markets.length && <span>No country comparison data available.</span>}
                </div>
              </section>
            </div>
            <footer className="report-single-footer">Based on available dataset records. Past sales do not guarantee future demand.</footer>
          </article>
        </main>
      </div>
    </div>
  )
}
