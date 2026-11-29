import { apiGet, apiPost } from "./api"

const demoStorageKey = "beautytrend-demo-report-draft"
const oldSharedStorageKey = "beautytrend-report-draft"

function getDemoDraft() {
  try {
    const draft = JSON.parse(sessionStorage.getItem(demoStorageKey) || "[]")
    return Array.isArray(draft) ? draft : []
  } catch {
    return []
  }
}

function saveDemoDraft(draft) {
  sessionStorage.setItem(demoStorageKey, JSON.stringify(draft))
  return draft
}

async function getAccountDraft() {
  const result = await apiGet("/api/auth/report-products")
  let products = result.products || []
  try {
    const oldSharedDraft = JSON.parse(sessionStorage.getItem(oldSharedStorageKey) || "[]")
    if (Array.isArray(oldSharedDraft) && oldSharedDraft.length) {
      if (!products.length) {
        const migrated = oldSharedDraft.slice(0, 5).filter((item) => item?.name && item?.sourceCountry)
        const saved = await apiPost("/api/auth/report-products", { action: "replace", products: migrated })
        products = saved.products || []
      }
      sessionStorage.removeItem(oldSharedStorageKey)
    }
  } catch {
    // Keep the PostgreSQL copy as the source of truth if browser storage is unavailable.
  }
  return products
}

export async function getReportDraft({ isDemo = false } = {}) {
  return isDemo ? getDemoDraft() : getAccountDraft()
}

function productKey(product) {
  return [product.sourceCountry, product.category, product.name]
    .map((value) => String(value || "").trim().toLowerCase())
    .join("::")
}

export async function addReportDraftProduct(product, { isDemo = false } = {}) {
  if (isDemo) {
    const draft = getDemoDraft()
    return saveDemoDraft([...draft.filter((item) => productKey(item) !== productKey(product)), product])
  }
  await getAccountDraft()
  const result = await apiPost("/api/auth/report-products", { action: "add", ...product })
  return result.products || []
}

export async function replaceReportDraftProducts(products, { isDemo = false } = {}) {
  if (isDemo) return saveDemoDraft(products)
  const result = await apiPost("/api/auth/report-products", { action: "replace", products })
  return result.products || []
}

export async function clearReportDraft({ isDemo = false } = {}) {
  if (isDemo) return saveDemoDraft([])
  const result = await apiPost("/api/auth/report-products", { action: "clear" })
  return result.products || []
}

export async function removeReportDraftProduct(product, { isDemo = false } = {}) {
  if (isDemo) {
    return saveDemoDraft(getDemoDraft().filter((item) => productKey(item) !== productKey(product)))
  }
  const result = await apiPost("/api/auth/report-products", { action: "remove", ...product })
  return result.products || []
}
