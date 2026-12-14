import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, directionsLink, fmtSlot, itemText, ksh } from '../../api.js'

export default function Stop() {
  const { id } = useParams()
  const [o, setO] = useState(null)
  const [kg, setKg] = useState('')
  const [counts, setCounts] = useState({})
  const [note, setNote] = useState('')
  const [photo, setPhoto] = useState(null)
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => api(`/api/rider/orders/${id}`).then((r) => {
    setO(r)
    setCounts(Object.fromEntries(r.items.filter((i) => i.unit !== 'kg').map((i) => [i.id, i.qty])))
    return r
  }).catch((e) => setErr(e.message)), [id])
  useEffect(() => { load() }, [load])

  const run = async (fn, ok) => {
    setErr(''); setMsg(''); setBusy(true)
    try { const r = await fn(); if (r) setO(r); if (ok) setMsg(ok) } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  const pickup = () => run(async () => {
    const r = await api(`/api/rider/orders/${id}/pickup`, { method: 'POST', body: {
      weight_kg: hasKg ? parseFloat(kg) : null, note,
      items: Object.entries(counts).map(([item_id, qty]) => ({ item_id: +item_id, qty: +qty })) } })
    if (photo) {
      const form = new FormData(); form.append('file', photo)
      await api(`/api/rider/orders/${id}/photo`, { method: 'POST', form })
    }
    return r
  }, 'Picked up. The bill has been calculated.')
  const requestPay = () => run(() => api(`/api/rider/orders/${id}/request-payment`, { method: 'POST' }), 'M-Pesa prompt sent to the customer’s phone.')
  const startDelivery = () => run(() => api(`/api/rider/orders/${id}/start-delivery`, { method: 'POST' }), 'Customer can see you are on the way.')
  const deliver = () => run(() => api(`/api/rider/orders/${id}/deliver`, { method: 'POST' }), 'Delivered.')

  if (!o) return err ? <div className="err">{err}</div> : <p className="mute">Loading…</p>
  const hasKg = o.items.some((i) => i.unit === 'kg')
  const phone = '0' + o.customer.phone.slice(3)

  return <>
    <Link to="/" className="btn ghost small">← Route</Link>
    <h1>{o.status === 'booked' ? 'Pickup' : ['ready', 'out_for_delivery'].includes(o.status) ? 'Delivery' : o.status === 'delivered' ? 'Delivered' : 'At the facility'}: {o.customer.name}</h1>
    <div className="card">
      <div>{o.place}</div>
      <div className="mute">{o.area.name}, {o.area.county} County · {fmtSlot(o.slot)}</div>
      <div className="mute">GPS pin {o.lat.toFixed(5)}, {o.lng.toFixed(5)} (±{o.accuracyM} m)</div>
      {o.notes && <div className="note">Customer note: {o.notes}</div>}
      <div className="btns">
        <a className="btn ghost" href={`tel:+${o.customer.phone}`}>Call {phone}</a>
        <a className="btn blue" href={directionsLink(o.lat, o.lng)} target="_blank" rel="noopener noreferrer">Directions</a>
      </div>
    </div>
    <div className="card"><b>Order {o.code}</b><div className="mute">{o.items.map(itemText).join(', ')}</div>
      {o.bill && <div className="row" style={{ marginTop: 6 }}><span>Bill {o.weightKg ? `(${o.weightKg} kg)` : ''}</span><b>{ksh(o.bill.total)}</b></div>}
      {o.bill && <div className="row"><span>Payment</span>{o.paid ? <span className="pill ok">Paid</span> : <span className="pill due">{o.payment?.status === 'pending' ? 'Prompt sent' : 'Not paid'}</span>}</div>}
    </div>

    {o.status === 'booked' && <div className="card">
      {hasKg && <><label htmlFor="kg">Weight on the scale (kg)</label>
        <input id="kg" type="number" inputMode="decimal" min="0.1" step="0.1" value={kg} onChange={(e) => setKg(e.target.value)} placeholder="e.g. 6.4" /></>}
      {o.items.filter((i) => i.unit !== 'kg').map((i) => <div key={i.id}>
        <label htmlFor={`c${i.id}`}>{i.name}: count ({i.unit === 'pair' ? 'pairs' : 'items'})</label>
        <input id={`c${i.id}`} type="number" inputMode="numeric" min="1" value={counts[i.id] ?? ''} onChange={(e) => setCounts({ ...counts, [i.id]: e.target.value })} />
      </div>)}
      <label htmlFor="photo">Photo of the bag and items</label>
      <input id="photo" type="file" accept="image/*" capture="environment" onChange={(e) => setPhoto(e.target.files[0] || null)} />
      <label htmlFor="rnote">Stains or damage noted with the customer</label>
      <textarea id="rnote" value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} />
      <p className="mute">Tag the bag with <b>{o.code}</b> before you leave.</p>
      <button className="btn" onClick={pickup} disabled={busy || (hasKg && !(parseFloat(kg) > 0))}>Confirm pickup and send bill</button>
    </div>}

    {o.bill && !o.paid && o.status !== 'booked' && <button className="btn pay" onClick={requestPay} disabled={busy}>Send M-Pesa prompt to customer</button>}
    {o.status === 'ready' && <button className="btn blue" style={{ marginTop: 10 }} onClick={startDelivery} disabled={busy}>Start delivery</button>}
    {(o.status === 'ready' || o.status === 'out_for_delivery') && <button className="btn" style={{ marginTop: 10 }} onClick={deliver} disabled={busy || !o.paid}>
      {o.paid ? 'Mark delivered' : 'Mark delivered (after payment)'}</button>}
    {!o.paid && o.payment?.status === 'pending' && <button className="btn ghost" style={{ marginTop: 10 }} onClick={() => load()}>Check payment</button>}
    {msg && <div className="note" role="status">{msg}</div>}
    {err && <div className="err" role="alert">{err}</div>}
  </>
}
