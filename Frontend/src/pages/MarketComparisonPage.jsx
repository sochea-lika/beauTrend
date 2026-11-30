import { useEffect, useMemo, useState } from "react"
import DataDisclaimer from "../components/common/DataDisclaimer"
import ComparisonHighlights from "../components/comparison/ComparisonHighlights"
import CountryBarChart from "../components/comparison/CountryBarChart"
import MarketSelector from "../components/comparison/MarketSelector"
import { apiGet, DATA_COUNTRIES } from "../services/api"

const codeByCountry = { "South Korea": "KR", Malaysia: "MY", Singapore: "SG", Thailand: "TH" }
const periods = { "Last 3 months": 3, "Last 6 months": 6, "Last 12 months": 12 }
const marketCategories = ["Skincare", "Makeup", "Hair Care", "Fragrance", "Body Care"]

export default function MarketComparisonPage() {
  const [markets, setMarkets] = useState([])
  const [categories, setCategories] = useState([])
  const [category, setCategory] = useState("")
  const [time, setTime] = useState("Last 6 months")
  const [selected, setSelected] = useState([])
  const [marketData, setMarketData] = useState([])

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      apiGet("/api/countries", {}, { signal: controller.signal }),
    ]).then(([countryRows]) => {
      const availableMarkets = (countryRows || [])
        .filter((row) => DATA_COUNTRIES.includes(row.name))
        .map((row) => ({ name: row.name, code: codeByCountry[row.name] }))
      setMarkets(availableMarkets)
      setSelected(availableMarkets.map((item) => item.name))
      setCategories(marketCategories)
      setCategory((current) => marketCategories.includes(current) ? current : marketCategories[0])
    }).catch((error) => {
      if (error.name !== "AbortError") console.error("Failed to load comparison filters", error)
    })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!category) { setMarketData([]); return undefined }
    const controller = new AbortController()
    apiGet("/api/market-comparison", { category, months: periods[time] }, { signal: controller.signal })
      .then((result) => setMarketData(result.markets || []))
      .catch((error) => {
        if (error.name !== "AbortError") {
          console.error("Failed to load category comparison", error)
          setMarketData([])
        }
      })
    return () => controller.abort()
  }, [category, time])

  const visible = useMemo(() => marketData.filter((market) => selected.includes(market.name)), [marketData, selected])
  const leader = [...visible].sort((a, b) => Number(b.index || 0) - Number(a.index || 0))[0]
  const fastest = [...visible].sort((a, b) => b.growth - a.growth)[0]
  const toggle = (name) => {
    if (selected.includes(name) && selected.length === 1) return
    setSelected(selected.includes(name) ? selected.filter((item) => item !== name) : [...selected, name])
  }

  return (
    <div className="page-stack">
      <MarketSelector
        markets={markets}
        selected={selected}
        onToggle={toggle}
        category={category}
        onCategory={setCategory}
        time={time}
        onTime={setTime}
        categories={categories}
      />
      {leader && fastest && (
        <>
          <div className="comparison-grid">
            <CountryBarChart markets={visible} category={category} time={time} leader={leader.name} />
            <ComparisonHighlights markets={visible} leader={leader} fastest={fastest} />
          </div>
        </>
      )}
      <DataDisclaimer>
        The percentage compares each country’s latest month with its own first month in the selected period (=100%). It measures relative change in recorded sales, not the size of each country or every customer’s interest.
      </DataDisclaimer>
    </div>
  )
}