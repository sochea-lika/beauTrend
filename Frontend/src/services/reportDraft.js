const storageKey = "beautytrend-report-draft"

function productKey(product) {
  return [product.sourceCountry, product.category, product.name]
    .map((value) => String(value || "").trim().toLowerCase())
    .join("::")
}

export function addReportDraftProduct(product) {
  let draft = []
  try {
    draft = JSON.parse(sessionStorage.getItem(storageKey) || "[]")
  } catch {
    draft = []
  }
  const next = [...draft.filter((item) => productKey(item) !== productKey(product)), product]
  sessionStorage.setItem(storageKey, JSON.stringify(next))
  return next
}

export function clearReportDraft() {
  sessionStorage.removeItem(storageKey)
}

export function removeReportDraftProduct(product) {
  let draft = []
  try {
    draft = JSON.parse(sessionStorage.getItem(storageKey) || "[]")
  } catch {
    draft = []
  }
  const next = draft.filter((item) => productKey(item) !== productKey(product))
  sessionStorage.setItem(storageKey, JSON.stringify(next))
  return next
}
