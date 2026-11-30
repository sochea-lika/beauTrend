import { formatNumber } from "../../services/api"

export default function ComparisonHighlights({ markets, leader, fastest }) {
  return (
    <section className="surface comparison-status">
      <span className="eyebrow-label">At a glance</span>
      <h2>Market Highlights</h2>
      <div className="market-highlight-list">
        {markets.map((market) => (
          <div className="market-highlight-row" key={market.name}>
            <i>{market.code}</i>
            <div>
              <strong>{market.name}</strong>
              <small>
                Percentage: {formatNumber(market.index || 0)}% · {formatNumber(market.units_sold)} units
                {market.name === fastest.name && market.growth != null
                  ? ` · Recent change ${market.growth > 0 ? "+" : ""}${market.growth}%`
                  : ""}
              </small>
            </div>
            {market.name === leader.name && <b>Highest percentage</b>}
          </div>
        ))}
      </div>
    </section>
  )
}
