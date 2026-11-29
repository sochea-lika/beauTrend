export default function ComparisonTable({ leader, fastest }) {
  return (
    <section className="surface comparison-status">
      <span className="eyebrow-label">At a glance</span>
      <h2>Market Highlights</h2>
      <div className="market-highlight-row">
        <i>{leader.code}</i>
        <div><span>Most units sold</span><strong>{leader.name}</strong><small>{Number(leader.units_sold || 0).toLocaleString()} units in this period</small></div>
      </div>
      <div className="market-highlight-row">
        <i>{fastest.code}</i>
        <div><span>Largest recent increase</span><strong>{fastest.name}</strong><small>Recorded units sold changed {fastest.growth}% in this period</small></div>
      </div>
    </section>
  )
}
