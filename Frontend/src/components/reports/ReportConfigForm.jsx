import { FileText } from "lucide-react"

export default function ReportConfigForm({
  reportType,
  reportPeriod,
  country,
  onCountry,
  sourceCountry,
  onSourceCountry,
  sourceCountries,
  category,
  onCategory,
  categories,
  productSearch,
  onProductSearch,
  onGenerate,
  dirty,
}) {
  return (
    <section className="surface report-config">
      <div className="section-heading">
        <div>
          <span className="eyebrow-label">Report builder</span>
          <h2>Create a beauty market report</h2>
          <p>Filter products by country and category, then choose which ones to include.</p>
        </div>
        {dirty && <span className="report-dirty-note">Changes are not in the report yet. Generate it again to update.</span>}
      </div>
      <div className="report-form-grid report-form-grid--report">
        <div className="report-readonly-field">
          <span>Report type</span>
          <strong>{reportType}</strong>
        </div>
        <label>
          <span>Report market</span>
          <select value={country} onChange={(event) => onCountry(event.target.value)}>
            {["Cambodia", "Thailand", "Vietnam", "South Korea", "Japan"].map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
        <label>
          <span>Dataset country</span>
          <select value={sourceCountry} onChange={(event) => onSourceCountry(event.target.value)}>
            <option value="">All countries</option>
            {sourceCountries.map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
        <label>
          <span>Category</span>
          <select value={category} onChange={(event) => onCategory(event.target.value)}>
            <option value="">All categories</option>
            {categories.map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
        <label>
          <span>Search products</span>
          <input
            className="report-product-filter-search"
            value={productSearch}
            onChange={(event) => onProductSearch(event.target.value)}
            placeholder="Type a product name"
          />
        </label>
        <div className="report-readonly-field">
          <span>Report period</span>
          <strong>{reportPeriod}</strong>
        </div>
      </div>
      <button className="button button--primary report-generate" onClick={onGenerate}>
        <FileText size={17} /> Generate report
      </button>
    </section>
  )
}
