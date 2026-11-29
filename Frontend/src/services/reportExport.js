function fileName(country, extension) {
  return `BeautyTrend-${country}-Trend-Opportunity-Report.${extension}`
}

const chartColors = [
  [59, 31, 58],
  [196, 124, 104],
  [89, 123, 112],
  [164, 123, 66],
  [123, 101, 143],
]

export async function exportPdf({
  reportType,
  country,
  products,
  generatedAt,
  reportPeriod,
}) {
  const [{ jsPDF }, autoTableModule] = await Promise.all([
    import("jspdf"),
    import("jspdf-autotable"),
  ])
  const autoTable = autoTableModule.default
  const doc = new jsPDF()
  const ranked = [...products].sort((a, b) => Number(b.units_sold || 0) - Number(a.units_sold || 0))
  const top = ranked[0]
  const fastestProduct = [...products].sort((a, b) => b.growth - a.growth)[0]
  const marketRows = top.marketRows || []
  const leader = [...marketRows].sort((a, b) => b.score - a.score)[0]
  const fastestMarket = [...marketRows].sort((a, b) => b.growth - a.growth)[0]
  const categories = [...new Set(products.map((product) => product.category))]

  const header = (section, page) => {
    doc.setFillColor(59, 31, 58)
    doc.rect(0, 0, 210, 24, "F")
    doc.setTextColor(255, 255, 255)
    doc.setFontSize(16)
    doc.text("BeautyTrend", 14, 15)
    doc.setFontSize(8)
    doc.text(`BEAUTY INDUSTRY INTELLIGENCE · ${page}/7`, 196, 15, {
      align: "right",
    })
    doc.setTextColor(59, 31, 58)
    doc.setFontSize(18)
    doc.text(section, 14, 39)
  }
  const footer = () => {
    doc.setFontSize(7)
    doc.setTextColor(120, 105, 114)
    doc.text(
      "Based on available dataset records. Past sales do not guarantee future demand.",
      14,
      289,
    )
  }
  const addPage = (section, page) => {
    if (page > 1) doc.addPage()
    header(section, page)
  }

  addPage(reportType, 1)
  doc.setTextColor(75, 66, 71)
  doc.setFontSize(10)
  doc.text(
    `${country} Market · Asian Beauty Trends\nReport period: ${reportPeriod}\nGenerated: ${generatedAt}\nCategories: ${categories.join(", ")}`,
    14,
    54,
  )
  autoTable(doc, {
    startY: 83,
    head: [["Products analyzed", "Markets compared", "Target market"]],
    body: [[products.length, marketRows.length, country]],
    theme: "grid",
    headStyles: { fillColor: [216, 185, 138], textColor: [59, 31, 58] },
    styles: { halign: "center", cellPadding: 7 },
  })
  doc.setTextColor(59, 31, 58)
  doc.setFontSize(13)
  doc.text("01 · Executive Summary", 14, 132)
  doc.setTextColor(75, 66, 71)
  doc.setFontSize(9)
  doc.text(
    `This report summarizes recorded sales for the selected products in ${country}. ${top.name} has the most recorded units among the selected products.`,
    14,
    145,
    { maxWidth: 180 },
  )
  footer()

  addPage("02 · Emerging Beauty Trends", 2)
  autoTable(doc, {
    startY: 48,
    head: [
      [
        "Product",
        "Status",
        "Category",
        "Origin",
        "Units sold",
        "Growth",
        "Average price",
      ],
    ],
    body: ranked.map((product) => [
      product.name,
      product.trendStatus,
      product.category,
      product.origin,
      Number(product.units_sold || 0).toLocaleString(),
      product.growth == null ? product.trendStatus : `${product.growth > 0 ? "+" : ""}${product.growth}%`,
      product.price,
    ]),
    styles: { fontSize: 7.5, cellPadding: 3 },
    headStyles: { fillColor: [91, 52, 81] },
    alternateRowStyles: { fillColor: [250, 245, 247] },
  })
  footer()

  addPage("03 · Product Trend Analysis", 3)
  doc.setTextColor(75, 66, 71)
  doc.setFontSize(8)
  doc.text(
    "Monthly recorded units, scaled to each product's highest month.",
    14,
    49,
  )
  const chart = { x: 18, y: 62, width: 174, height: 82 }
  doc.setDrawColor(232, 225, 220)
  ;[25, 50, 75].forEach((value) => {
    const y = chart.y + chart.height - (value / 100) * chart.height
    doc.line(chart.x, y, chart.x + chart.width, y)
  })
  products.forEach((product, productIndex) => {
    const color = chartColors[productIndex % chartColors.length]
    doc.setDrawColor(...color)
    doc.setLineWidth(0.8)
    product.history.slice(1).forEach((value, pointIndex) => {
      const previous = product.history[pointIndex]
      const x1 =
        chart.x + (pointIndex / (product.history.length - 1)) * chart.width
      const x2 =
        chart.x +
        ((pointIndex + 1) / (product.history.length - 1)) * chart.width
      const y1 = chart.y + chart.height - (previous / 100) * chart.height
      const y2 = chart.y + chart.height - (value / 100) * chart.height
      doc.line(x1, y1, x2, y2)
    })
    doc.setTextColor(...color)
    doc.setFontSize(7)
    doc.text(product.name, 18 + productIndex * 36, 154, { maxWidth: 34 })
  })
  doc.setFillColor(250, 245, 247)
  doc.roundedRect(14, 174, 182, 42, 3, 3, "F")
  doc.setTextColor(156, 118, 87)
  doc.setFontSize(8)
  doc.text("TOP TREND TAKEAWAY", 19, 186)
  doc.setTextColor(59, 31, 58)
  doc.setFontSize(10)
  doc.text(
    `${top.name} has the most recorded units. ${fastestProduct.name} has the largest recent recorded change (${fastestProduct.growth == null ? fastestProduct.trendStatus : `${fastestProduct.growth > 0 ? "+" : ""}${fastestProduct.growth}%`}).`,
    19,
    198,
    { maxWidth: 170 },
  )
  footer()

  addPage("04 · Asian Market Comparison", 4)
  autoTable(doc, {
    startY: 48,
    head: [["Rank", "Market", "Units sold", "Change %", "Status"]],
    body: [...marketRows]
      .sort((a, b) => b.score - a.score)
      .map((market, index) => [
        index + 1,
        market.name,
        Number(market.units_sold || 0).toLocaleString(),
        `+${market.growth}%`,
        market.status,
      ]),
    styles: { fontSize: 8, cellPadding: 4 },
    headStyles: { fillColor: [91, 52, 81] },
  })
  doc.setFillColor(250, 245, 247)
  doc.roundedRect(14, 145, 182, 42, 3, 3, "F")
  doc.setTextColor(156, 118, 87)
  doc.setFontSize(8)
  doc.text("MARKET INSIGHTS", 19, 157)
  doc.setTextColor(59, 31, 58)
  doc.setFontSize(10)
  doc.text(
    `${leader?.name || "No market"} has the most recorded units; ${fastestMarket?.name || "No market"} had the largest recent change.`,
    19,
    169,
    { maxWidth: 170 },
  )
  footer()

  addPage("05 · Cambodia Business Opportunities", 5)
  doc.setFontSize(10)
  doc.setTextColor(65, 58, 62)
  const opportunities = [
    `Review recorded sales for ${top.name} and other ${top.category.toLowerCase()} products.`,
    "Explore clear product positioning for Cambodian cosmetics customers.",
    "Start with a small assortment and compare customer feedback with local competitors.",
    "Validate supplier quality, regulations, and current retail prices before scaling.",
  ]
  opportunities.forEach((item, index) => {
    doc.setFillColor(index % 2 ? 250 : 247, 243, 240)
    doc.roundedRect(14, 51 + index * 39, 182, 30, 3, 3, "F")
    doc.setTextColor(59, 31, 58)
    doc.text(`${index + 1}`, 21, 69 + index * 39)
    doc.setTextColor(65, 58, 62)
    doc.text(item, 33, 62 + index * 39, { maxWidth: 155 })
  })
  footer()

  addPage("06 · Recorded Price Reference", 6)
  autoTable(doc, {
    startY: 48,
    head: [["Product", "Average recorded price", "Currency"]],
    body: ranked.map((product) => [product.name, product.price, "USD"]),
    styles: { fontSize: 8, cellPadding: 4 },
    headStyles: { fillColor: [91, 52, 81] },
    alternateRowStyles: { fillColor: [250, 245, 247] },
  })
  doc.setTextColor(75, 66, 71)
  doc.setFontSize(8)
  doc.text(
    "Prices are averages from available dataset records and may not match current store prices.",
    14,
    doc.lastAutoTable.finalY + 13,
  )
  footer()

  addPage("07 · Data Limitations", 7)
  doc.setFillColor(250, 245, 247)
  doc.roundedRect(14, 49, 182, 48, 3, 3, "F")
  doc.setTextColor(65, 58, 62)
  doc.setFontSize(9)
  doc.text(
    "This report summarizes available dataset records. It does not predict future sales or represent every customer.",
    20,
    63,
    { maxWidth: 168 },
  )
  doc.text(
    "• Records may not cover every product or shop.\n• Recent changes can be affected by incomplete data.\n• Check local prices before making business decisions.\n• Customer preferences and competition can change.",
    18,
    119,
    { lineHeightFactor: 1.8 },
  )
  footer()
  doc.save(fileName(country, "pdf"))
}

export async function exportOnePagePdf(report) {
  const [{ jsPDF }, autoTableModule] = await Promise.all([
    import("jspdf"),
    import("jspdf-autotable"),
  ])
  const autoTable = autoTableModule.default
  const doc = new jsPDF({ format: "a4", unit: "mm" })
  const products = [...report.products].sort((a, b) => Number(b.units_sold || 0) - Number(a.units_sold || 0))
  const top = products[0]
  const markets = top?.marketRows || []
  const statusText = (product) => product.growth == null
    ? product.trendStatus
    : `${product.growth > 0 ? "+" : ""}${product.growth}%`

  doc.setFillColor(59, 31, 58)
  doc.rect(0, 0, 210, 25, "F")
  doc.setTextColor(255, 255, 255)
  doc.setFontSize(16)
  doc.text("BeautyTrend", 12, 16)
  doc.setFontSize(8)
  doc.text("ONE-PAGE MARKET SUMMARY", 198, 15, { align: "right" })

  doc.setTextColor(59, 31, 58)
  doc.setFontSize(17)
  doc.text(report.reportType || "Beauty Market Report", 12, 38)
  doc.setTextColor(100, 90, 96)
  doc.setFontSize(9)
  doc.text(`${report.country} target market  |  ${report.reportPeriod}  |  Created ${report.generatedAt}`, 12, 45)

  const cards = [
    [`${products.length}`, "products selected"],
    [top?.name || "-", "most units sold"],
    [Number(top?.units_sold || 0).toLocaleString(), "units in source data"],
  ]
  cards.forEach(([value, label], index) => {
    const x = 12 + index * 63
    doc.setFillColor(250, 245, 247)
    doc.roundedRect(x, 51, 59, 20, 2, 2, "F")
    doc.setTextColor(59, 31, 58)
    doc.setFontSize(10)
    doc.text(String(value).slice(0, 28), x + 3, 59)
    doc.setTextColor(120, 105, 114)
    doc.setFontSize(7)
    doc.text(label, x + 3, 66)
  })

  doc.setTextColor(59, 31, 58)
  doc.setFontSize(10)
  doc.text("Selected products", 12, 79)
  autoTable(doc, {
    startY: 82,
    margin: { left: 12, right: 12 },
    head: [["Product", "Category", "Source country", "Units sold", "Month change", "Avg. price"]],
    body: products.map((product) => [
      product.name,
      product.category,
      product.origin,
      Number(product.units_sold || 0).toLocaleString(),
      statusText(product),
      product.price,
    ]),
    theme: "grid",
    styles: { fontSize: 7, cellPadding: 2, overflow: "ellipsize" },
    headStyles: { fillColor: [91, 52, 81] },
    columnStyles: {
      0: { cellWidth: 48 }, 1: { cellWidth: 30 }, 2: { cellWidth: 31 },
      3: { cellWidth: 23, halign: "right" }, 4: { cellWidth: 32 }, 5: { cellWidth: 22 },
    },
  })

  const chart = { x: 14, y: 139, width: 182, height: 42 }
  doc.setTextColor(59, 31, 58)
  doc.setFontSize(10)
  doc.text("Monthly sales pattern", 12, 133)
  doc.setDrawColor(232, 225, 220)
  ;[25, 50, 75].forEach((value) => {
    const y = chart.y + chart.height - (value / 100) * chart.height
    doc.line(chart.x, y, chart.x + chart.width, y)
  })
  products.forEach((product, productIndex) => {
    const color = chartColors[productIndex % chartColors.length]
    doc.setDrawColor(...color)
    const values = product.history || []
    values.slice(1).forEach((value, pointIndex) => {
      const previous = values[pointIndex]
      const x1 = chart.x + (pointIndex / Math.max(1, values.length - 1)) * chart.width
      const x2 = chart.x + ((pointIndex + 1) / Math.max(1, values.length - 1)) * chart.width
      const y1 = chart.y + chart.height - (Number(previous || 0) / 100) * chart.height
      const y2 = chart.y + chart.height - (Number(value || 0) / 100) * chart.height
      doc.line(x1, y1, x2, y2)
    })
  })
  doc.setTextColor(120, 105, 114)
  doc.setFontSize(7)
  doc.text("Lines are scaled to each product's highest month.", 12, 185)

  doc.setTextColor(59, 31, 58)
  doc.setFontSize(10)
  doc.text(`${top?.name || "Product"} sales by country`, 12, 198)
  autoTable(doc, {
    startY: 201,
    margin: { left: 12, right: 12 },
    head: [["Country", "Units sold", "Change from previous month", "Records"]],
    body: [...markets]
      .sort((a, b) => Number(b.units_sold || 0) - Number(a.units_sold || 0))
      .map((market) => [
        market.name,
        Number(market.units_sold || 0).toLocaleString(),
        market.growth == null ? market.status : `${market.growth > 0 ? "+" : ""}${market.growth}%`,
        Number(market.records || 0).toLocaleString(),
      ]),
    theme: "grid",
    styles: { fontSize: 8, cellPadding: 2.5 },
    headStyles: { fillColor: [91, 52, 81] },
  })

  doc.setTextColor(120, 105, 114)
  doc.setFontSize(7)
  doc.text("Based on available dataset records. Past sales do not guarantee future demand.", 12, 282)
  doc.save(fileName(report.country, "pdf"))
}

function escapeCsv(value) {
  const text = String(value ?? "")
  return `"${text.replaceAll('"', '""')}"`
}

export function buildCsv({ country, products, reportPeriod, generatedAt }) {
  const headers = [
    "Report Period",
    "Generated",
    "Target Market",
    "Product",
    "Category",
    "Origin",
    "Trend Status",
    "Units Sold",
    "Units Change %",
    "Compared Country",
    "Country Units Sold",
    "Country Growth %",
    "Average Recorded Price",
    "Currency",
    "Data Note",
  ]
  const rows = products.flatMap((product) =>
    (product.marketRows || []).map((market) => [
      reportPeriod,
      generatedAt,
      country,
      product.name,
      product.category,
      product.origin,
      product.trendStatus,
      product.units_sold,
      product.growth,
      market.name,
      market.units_sold,
      market.growth,
      product.price,
      "USD",
      "Dataset records; past sales do not guarantee future demand.",
    ]),
  )
  return [headers, ...rows]
    .map((row) => row.map(escapeCsv).join(","))
    .join("\n")
}

export function exportCsv(report) {
  const blob = new Blob([buildCsv(report)], {
    type: "text/csv;charset=utf-8",
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = fileName(report.country, "csv")
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
