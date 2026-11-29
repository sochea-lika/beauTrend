import { ArrowRight, Lightbulb } from "lucide-react"
import { formatNumber } from "../../services/api"

export default function MarketInsightCard({ category, leader, fastest, fastestGrowth, markets, expanded, onToggle }) {
  const marketTotals = markets.map((market) => `${market.name}: ${formatNumber(market.units_sold)} units`).join(" · ")
  return (
    <section className="insight-card insight-card--wide">
      <span className="insight-card__icon"><Lightbulb size={22} /></span>
      <span className="eyebrow-label">Market summary</span>
      <h2>{category} products have the most recorded sales in {leader}; {fastest} has the fastest recent change.</h2>
      <p>{marketTotals}. {fastest} had the largest recent change ({fastestGrowth}%).</p>
      {expanded && <div className="expanded-note">Use these totals to compare the dataset. Check local prices, customer feedback, and product availability before making a business decision.</div>}
      <button className="button button--secondary" onClick={onToggle}>{expanded ? "Hide details" : "Read more"} <ArrowRight size={15} /></button>
    </section>
  )
}
