import { formatNumber } from "../../services/api"

export default function CountryBarChart({ markets, category, time, leader }) {
  return (
    <section className="surface country-bars-card">
      <div className="section-heading">
        <div>
          <span className="eyebrow-label">Category sales · {time}</span>
          <h2>Sales for {category} products by country</h2>
          <p>
            Bars compare recorded units sold. The country with the most units is shown as 100; the other bars are scaled against it.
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
                {market.name === leader && <small>Most units recorded</small>}
              </div>
            </div>
            <span><i style={{ width: market.score + "%" }} /></span>
            <b>{formatNumber(market.units_sold)} units</b>
          </div>
        ))}
      </div>
    </section>
  )
}
