const BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').trim().replace(/\/$/, '')
const KEY = 'low.admin.session'

export const session = {
  get() {
    try { return JSON.parse(localStorage.getItem(KEY)) } catch { return null }
  },
  set(s) {
    try { s ? localStorage.setItem(KEY, JSON.stringify(s)) : localStorage.removeItem(KEY) } catch { /* private mode */ }
  },
}

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status }
}

export async function api(path, { method = 'GET', body, form } = {}) {
  const s = session.get()
  const headers = {}
  if (s?.token) headers.Authorization = `Bearer ${s.token}`
  if (body) headers['Content-Type'] = 'application/json'
  let res
  try {
    res = await fetch(BASE + path, { method, headers, body: form || (body ? JSON.stringify(body) : undefined) })
  } catch {
    throw new ApiError('No internet connection. Check your data or Wi-Fi and try again.', 0)
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 && s) { session.set(null); window.dispatchEvent(new Event('low-logout')) }
    const d = data.detail
    const msg = typeof d === 'string' ? d : Array.isArray(d) ? niceValidation(d) : 'Something went wrong. Try again.'
    throw new ApiError(msg, res.status)
  }
  return data
}

function niceValidation(list) {
  const f = list[0]?.loc?.at(-1)
  const names = { phone: 'phone number', password: 'password (at least 8 characters)', name: 'name', place: 'house or building details' }
  return names[f] ? `Check your ${names[f]}.` : 'Some details are missing or invalid.'
}

export const ksh = (n) => 'KES ' + Math.round(n || 0).toLocaleString('en-KE')
export const DAY = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
export const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
export const fmtDate = (iso) => { const [y, m, d] = iso.slice(0, 10).split('-').map(Number); const dt = new Date(y, m - 1, d); return `${DAY[dt.getDay()]} ${d} ${MON[m - 1]}` }
export const fmtSlot = (s) => s.replace('-', '–')
export const STATUS = {
  booked: 'Booked', picked_up: 'Picked up', washing: 'Washing', ready: 'Ready',
  out_for_delivery: 'On the way', delivered: 'Delivered', cancelled: 'Cancelled',
}
export const itemText = (it) => it.unit === 'kg' ? `${it.name} (${it.qty} kg est.)` : it.unit === 'pair' ? `${it.name} (${it.qty} pair${it.qty > 1 ? 's' : ''})` : `${it.qty} × ${it.name}`
export const mapLink = (lat, lng) => `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`
export const directionsLink = (lat, lng) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}&travelmode=driving`

export async function apiBlob(path) {
  const s = session.get()
  const res = await fetch(BASE + path, { headers: s?.token ? { Authorization: `Bearer ${s.token}` } : {} })
  if (!res.ok) throw new ApiError('Not found', res.status)
  return res.blob()
}
