import { useEffect, useState } from "react"
import EmptyState from "../common/EmptyState"

const initialVisibleProducts = 15

export default function ProductSelectionGrid({
  products,
  selectedProducts = [],
  selected,
  onToggle,
  onAll,
  onClear,
}) {
  const [showAll, setShowAll] = useState(false)
  const productById = new Map([...products, ...selectedProducts].map((product) => [product.id, product]))
  const orderedProducts = [...productById.values()].sort((a, b) =>
    Number(selected.includes(b.id)) - Number(selected.includes(a.id)),
  )
  const visibleProducts = showAll
    ? orderedProducts
    : orderedProducts.slice(0, initialVisibleProducts)

  useEffect(() => {
    setShowAll(false)
  }, [products])

  return (
    <section className="surface">
      <div className="section-heading">
        <div>
          <h2>Choose products</h2>
          <p>{selected.length} of 5 products selected{orderedProducts.length > initialVisibleProducts ? ` · Showing ${visibleProducts.length} of ${orderedProducts.length}` : ""}</p>
        </div>
        <div className="inline-actions">
          <button className="text-button" onClick={onAll}>Select up to 5</button>
          <button className="text-button" onClick={onClear}>Clear</button>
        </div>
      </div>
      {orderedProducts.length ? (
        <div className="product-selection-grid">
          {visibleProducts.map((product) => (
            <button
              className={selected.includes(product.id) ? "active" : ""}
              key={product.id}
              onClick={() => onToggle(product.id)}
              aria-pressed={selected.includes(product.id)}
            >
              <span className="product-mark" />
              <div>
                <strong>{product.name}</strong>
                <small>{product.brand || "Brand not listed"} · {product.origin}</small>
                <em>
                  {Number(product.records || 0).toLocaleString()} records
                  {product.units_sold != null ? " · " + Number(product.units_sold).toLocaleString() + " units sold" : ""}
                  {product.average_price != null ? " · Avg. $" + Number(product.average_price).toFixed(2) : ""}
                </em>
              </div>
              <b>{selected.includes(product.id) ? "✓" : "+"}</b>
            </button>
          ))}
        </div>
      ) : (
        <EmptyState title="No products found" message="Change the country, category, or search text to see products." />
      )}
      {orderedProducts.length > initialVisibleProducts && (
        <button
          className="product-selection-see-all"
          type="button"
          onClick={() => setShowAll((current) => !current)}
        >
          {showAll ? "See fewer products" : "See all products"}
        </button>
      )}
    </section>
  )
}
