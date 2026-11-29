import { useEffect, useRef, useState } from "react"
import { useLocation } from "react-router-dom"
import DataDisclaimer from "../components/common/DataDisclaimer"
import EmptyState from "../components/common/EmptyState"
import SinglePageReportPreview from "../components/reports/SinglePageReportPreview"
import ProductSelectionGrid from "../components/reports/ProductSelectionGrid"
import ReportConfigForm from "../components/reports/ReportConfigForm"
import ReportPreviewCard from "../components/reports/ReportPreviewCard"
import { useAuth } from "../context/AuthContext"
import { exportCsv, exportOnePagePdf } from "../services/reportExport"
import { apiGet, DATA_COUNTRIES, formatMoney } from "../services/api"
import { addReportDraftProduct, clearReportDraft, getReportDraft, removeReportDraftProduct, replaceReportDraftProducts } from "../services/reportDraft"

const reportType = "Beauty Market Trend & Opportunity Report"
const maximumProducts = 5

function toReportProduct(item) {
  return {
    ...item,
    name: item.product,
    id: [item.country, item.category, item.brand, item.product].join("::"),
    origin: item.country,
    interest: Number(item.units_sold || 0),
    growth: 0,
    trendStatus: "Recorded data",
    price: item.average_price == null ? "Unavailable" : formatMoney(item.average_price),
    history: Array(9).fill(0),
    marketRows: [],
  }
}

function getNavigationDraft(state) {
  if (Array.isArray(state?.reportDraft)) return state.reportDraft
  if (Array.isArray(state?.products)) {
    return state.products.map((name) => ({
      name,
      category: state.category || "",
      sourceCountry: state.sourceCountry || "South Korea",
    }))
  }
  return []
}

export default function ReportGeneratedPage() {
  const location = useLocation()
  const { isDemo } = useAuth()
  const initialDraft = getNavigationDraft(location.state)
  const [country, setCountry] = useState("Cambodia")
  const [sourceCountry, setSourceCountry] = useState(initialDraft[0]?.sourceCountry || location.state?.sourceCountry || "South Korea")
  const [category, setCategory] = useState(initialDraft[0]?.category || location.state?.category || "")
  const [draftProducts, setDraftProducts] = useState(initialDraft)
  const [categories, setCategories] = useState([])
  const [sourceCountries, setSourceCountries] = useState(DATA_COUNTRIES)
  const [productSearch, setProductSearch] = useState("")
  const [available, setAvailable] = useState([])
  const [productDetails, setProductDetails] = useState({})
  const [selected, setSelected] = useState([])
  const [generatedReport, setGeneratedReport] = useState(null)
  const [preview, setPreview] = useState(false)
  const [notice, setNotice] = useState("")
  const [loading, setLoading] = useState("")
  const [dirty, setDirty] = useState(false)
  const handledNavigation = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
    apiGet("/api/countries", {}, { signal: controller.signal })
      .then((rows) => setSourceCountries((rows || []).map((row) => row.name)))
      .catch((error) => {
        if (error.name !== "AbortError") console.error("Failed to load report countries", error)
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (handledNavigation.current === location.key) return
    handledNavigation.current = location.key
    if (!location.state) {
      let active = true
      getReportDraft({ isDemo }).then((nextDraft) => {
        if (!active) return
        setDraftProducts(nextDraft)
        setSourceCountry(nextDraft[0]?.sourceCountry || "South Korea")
        setCategory(nextDraft[0]?.category || "")
        setProductSearch("")
        setSelected([])
        setNotice(nextDraft.length ? "Your saved products are ready in the report builder." : "")
      }).catch((error) => {
        if (!active) return
        console.error("Failed to load your saved report products", error)
        setNotice(error.message || "Could not load your saved report products.")
      })
      return () => { active = false }
    }
    const nextDraft = getNavigationDraft(location.state)
    setDraftProducts(nextDraft)
    setSourceCountry(nextDraft[0]?.sourceCountry || location.state.sourceCountry || "South Korea")
    setCategory(nextDraft[0]?.category || location.state.category || "")
    setProductSearch("")
    setSelected([])
    setNotice(nextDraft.length
      ? "The selected product is ready in the report builder."
      : "")
  }, [isDemo, location.key, location.state])

  useEffect(() => {
    const controller = new AbortController()
    apiGet("/api/categories", sourceCountry ? { country: sourceCountry } : {}, { signal: controller.signal })
      .then((rows) => {
        const names = (rows || []).map((row) => row.category)
        setCategories(names)
        setCategory((current) => current && !names.includes(current) ? "" : current)
      })
      .catch((error) => {
        if (error.name !== "AbortError") console.error("Failed to load report categories", error)
      })
    return () => controller.abort()
  }, [sourceCountry])

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => {
      setLoading("products")
      const params = {
        country: sourceCountry || undefined,
        category: category || undefined,
        search: productSearch.trim() || undefined,
        limit: 1000,
        sort: "records",
      }
      apiGet("/api/products", params, { signal: controller.signal })
        .then((result) => {
          const rows = (result.items || []).map(toReportProduct)
          setAvailable(rows)
          setProductDetails((current) => {
            const next = { ...current }
            rows.forEach((product) => { next[product.id] = product })
            return next
          })
        })
        .catch((error) => {
          if (error.name !== "AbortError") {
            console.error("Failed to load report products", error)
            setAvailable([])
          }
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading("")
        })
    }, 200)
    return () => { clearTimeout(timer); controller.abort() }
  }, [sourceCountry, category, productSearch])

  useEffect(() => {
    if (!draftProducts.length) return undefined
    const controller = new AbortController()
    Promise.all(draftProducts.map(async (draft) => {
      const result = await apiGet("/api/products", {
        country: draft.sourceCountry,
        category: draft.category || undefined,
        search: draft.name,
        limit: 1000,
        sort: "records",
      }, { signal: controller.signal })
      const matches = (result.items || []).map(toReportProduct)
      return matches.find((item) => item.name.toLowerCase() === draft.name.toLowerCase())
    })).then((products) => {
      const resolved = products.filter(Boolean)
      setProductDetails((current) => ({
        ...current,
        ...Object.fromEntries(resolved.map((product) => [product.id, product])),
      }))
      setSelected((current) => [...new Set([...current, ...resolved.map((product) => product.id)])].slice(0, maximumProducts))
    }).catch((error) => {
      if (error.name !== "AbortError") {
        console.error("Failed to load products from the report draft", error)
        setNotice("One or more selected products could not be loaded. Check the filters and try again.")
      }
    })
    return () => controller.abort()
  }, [draftProducts])

  const markDirty = () => {
    if (generatedReport) setDirty(true)
  }
  const changeCountry = (value) => {
    setCountry(value)
    markDirty()
  }
  const changeSourceCountry = (value) => {
    setSourceCountry(value)
    markDirty()
  }
  const changeCategory = (value) => {
    setCategory(value)
    markDirty()
  }
  const changeProductSearch = (value) => {
    setProductSearch(value)
    markDirty()
  }
  const toggleProduct = async (id) => {
    if (!selected.includes(id) && selected.length >= maximumProducts) {
      setNotice("Choose up to 5 products for one report.")
      return
    }
    const removing = selected.includes(id)
    const product = productDetails[id]
    if (!product) return
    const draftProduct = { name: product.name, category: product.category || "", sourceCountry: product.origin }
    try {
      const nextDraft = removing
        ? await removeReportDraftProduct(draftProduct, { isDemo })
        : await addReportDraftProduct(draftProduct, { isDemo })
      setSelected((current) => removing
        ? current.filter((item) => item !== id)
        : current.includes(id) ? current : [...current, id])
      setDraftProducts(nextDraft)
      markDirty()
      setNotice("")
    } catch (error) {
      console.error("Could not update saved report products", error)
      setNotice(error.message || "Could not save this product to your report.")
    }
  }
  const selectProducts = async (next) => {
    const nextIds = next.slice(0, maximumProducts)
    const products = nextIds.map((id) => productDetails[id]).filter(Boolean).map((product) => ({
      name: product.name,
      category: product.category || "",
      sourceCountry: product.origin,
    }))
    try {
      const saved = await replaceReportDraftProducts(products, { isDemo })
      setSelected(nextIds)
      setDraftProducts(saved)
      setNotice("")
    } catch (error) {
      console.error("Could not save report product selection", error)
      setNotice(error.message || "Could not save your report selection.")
    }
    markDirty()
  }

  const generate = async () => {
    const products = selected.map((id) => productDetails[id]).filter(Boolean)
    if (!products.length) {
      setNotice("Choose at least one product from the filtered list.")
      return
    }
    setLoading("generate")
    setNotice("Building your report from the selected products…")
    try {
      const enriched = await Promise.all(products.map(async (product) => {
        const [series, comparison] = await Promise.all([
          apiGet("/api/series", {
            country: product.origin,
            product: product.name,
            category: product.category,
            interval: "month",
          }).catch(() => ({ points: [] })),
          apiGet("/api/market-comparison", {
            product: product.name,
            category: product.category,
            months: 3,
          }).catch(() => ({ markets: [] })),
        ])
        const points = series.points || []
        const monthlyUnits = points.map((point) => Number(point.units_sold || 0))
        const recent = monthlyUnits.slice(-9)
        while (recent.length < 9) recent.unshift(0)
        const peak = Math.max(1, ...recent)
        const latestPoint = points.at(-1)
        const latestPeriod = latestPoint?.period?.slice(0, 7)
        const latestMonthDate = latestPeriod ? new Date(`${latestPeriod}-01T00:00:00Z`) : null
        if (latestMonthDate) latestMonthDate.setUTCMonth(latestMonthDate.getUTCMonth() - 1)
        const previousPeriod = latestMonthDate?.toISOString().slice(0, 7)
        const previousPoint = points.find((point) => point.period?.slice(0, 7) === previousPeriod)
        const hasCurrentData = latestPoint?.units_sold != null
        const hasPreviousData = previousPoint?.units_sold != null
        const previous = Number(previousPoint?.units_sold || 0)
        const latest = Number(latestPoint?.units_sold || 0)
        const growth = !hasCurrentData || !hasPreviousData
          ? null
          : previous > 0
            ? Math.round(((latest - previous) / previous) * 100)
            : latest > 0 ? null : 0
        const trendStatus = growth == null
          ? hasCurrentData && hasPreviousData && latest > 0
            ? "New / No previous data"
            : "Insufficient data"
          : growth > 0 ? "More units sold" : growth < 0 ? "Fewer units sold" : "Little change"
        return {
          ...product,
          growth,
          trendStatus,
          history: recent.map((value) => Math.round(value / peak * 100)),
          marketRows: comparison.markets || [],
        }
      }))
      const latestDate = enriched.map((item) => item.latest_date).filter(Boolean).sort().at(-1)
      setGeneratedReport({
        reportType,
        country,
        sourceCountry,
        products: enriched,
        marketRows: enriched[0]?.marketRows || [],
        reportPeriod: latestDate ? "Dataset through " + latestDate : "Available dataset dates",
        generatedAt: new Date().toLocaleDateString(),
      })
      setDirty(false)
      setNotice("Report ready with " + enriched.length + " selected products.")
    } catch (error) {
      console.error("Failed to build report", error)
      setNotice("Could not build the report data. Please try again.")
    } finally {
      setLoading("")
    }
  }

  const download = async (type) => {
    if (!generatedReport) {
      setNotice("Generate a report before downloading.")
      return
    }
    setLoading(type)
    try {
      if (type === "pdf") await exportOnePagePdf(generatedReport)
      else await exportCsv(generatedReport)
      setNotice(type === "pdf" ? "PDF downloaded." : "CSV file downloaded.")
    } catch {
      setNotice("The report could not be downloaded. Please try again.")
    } finally {
      setLoading("")
    }
  }

  return (
    <div className="page-stack">
      {notice && (
        <div className="success-notice" role="status">
          {notice}
          <button onClick={() => setNotice("")} aria-label="Dismiss message">×</button>
        </div>
      )}
      <ReportConfigForm
        reportType={reportType}
        reportPeriod="Based on the selected products"
        country={country}
        onCountry={changeCountry}
        sourceCountry={sourceCountry}
        onSourceCountry={changeSourceCountry}
        sourceCountries={sourceCountries}
        category={category}
        onCategory={changeCategory}
        categories={categories}
        productSearch={productSearch}
        onProductSearch={changeProductSearch}
        onGenerate={generate}
        dirty={dirty}
      />
      <ProductSelectionGrid
        products={available}
        selectedProducts={selected.map((id) => productDetails[id]).filter(Boolean)}
        selected={selected}
        onToggle={toggleProduct}
        onAll={() => selectProducts(available.slice(0, maximumProducts).map((product) => product.id))}
        onClear={() => selectProducts([])}
      />
      {loading === "products" && <p className="muted-copy">Loading matching products…</p>}
      {generatedReport ? (
        <ReportPreviewCard
          country={generatedReport.country}
          count={generatedReport.products.length}
          reportType={generatedReport.reportType}
          onPreview={() => setPreview(true)}
          onPdf={() => download("pdf")}
          onCsv={() => download("csv")}
          loading={loading}
        />
      ) : (
        <EmptyState
          title="No report generated yet"
          message="Filter the products, select up to five, and generate a report."
        />
      )}
      <DataDisclaimer>
        The report summarizes records in the selected dataset. Past sales do not guarantee future customer demand.
      </DataDisclaimer>
      {preview && generatedReport && (
        <SinglePageReportPreview report={generatedReport} onClose={() => setPreview(false)} />
      )}
    </div>
  )
}
