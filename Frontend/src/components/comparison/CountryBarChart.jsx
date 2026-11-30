import { formatNumber } from "../../services/api"

export default function CountryBarChart({ markets, category, time, leader }) {
  const indexes = markets.map((market) => Number(market.index || 0))
  const scaleMax = Math.max(100, ...indexes)

  return (
    <section className="surface country-bars-card">
      <div className="section-heading">
        <div>
          <span className="eyebrow-label">Category momentum · {time}</span>
          <h2>Sales index for {category} products by country</h2>
          <p>
            Each market is indexed to its own first month in this period (=100), so countries with different dataset sizes can be compared fairly.
          </p>
        </div>
      </div>
      <div className="country-bars">
        {markets.map((market) => (
          <div className="country-bar-row" key={market.name}>
            <div>
              <i>{market.code}</i>
              <div className="country-bar-label-copy">
                <strong>{market.name}</strong>
                {market.name === leader
                  ? <small>Highest index</small>
                  : <small>{formatNumber(market.units_sold)} units</small>}
              </div>
            </div>
            <span><i style={{ width: (Number(market.index || 0) / scaleMax) * 100 + "%" }} /></span>
            <b>{formatNumber(market.index || 0)} index</b>
          </div>
        ))}
      </div>
    </section>
  )
}
