import { useCallback, useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, fmtDate, fmtSlot, itemText, ksh, mapLink } from '../../api.js'
import { payPill } from './Home.jsx'

const STEPS = [
  ['booked', 'Booked'], ['picked_up', 'Picked up and weighed'], ['washing', 'Washing'],
  ['ready', 'Ready'], ['out_for_delivery', 'On the way'], ['delivered', 'Delivered'],
]

export default function OrderDetail({ user }) {
  const { id } = useParams()
  const [o, setO] = useState(null)
  const [err, setErr] = useState('')
  const [sheet, setSheet] = useState(false)
  const [phone, setPhone] = useState('0' + user.phone.slice(3))
  const [busy, setBusy] = useState(false)
  const poll = useRef(null)

  const load = useCallback(() => api(`/api/orders/${id}`).then((r) => { setO(r); return r }).catch((e) => setErr(e.message)), [id])
  useEffect(() => { load(); return () => clearInterval(poll.current) }, [load])
  useEffect(() => { // keep the status fresh while the order is moving
    const t = setInterval(() => { if (document.visibilityState === 'visible') load() }, 30000)
    return () => clearInterval(t)
  }, [load])

  const watchPayment = () => {
    clearInterval(poll.current)
    let n = 0
    poll.current = setInterval(async () => {
      const r = await load()
      if (++n > 40 || !r || r.paid || r.payment?.status !== 'pending') clearInterval(poll.current)
    }, 3000)
  }

  const pay = async () => {
    setErr(''); setBusy(true)
    try { setO(await api(`/api/orders/${id}/pay`, { method: 'POST', body: { phone } })); setSheet(false); watchPayment() }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  const cancel = async () => {
    setErr('')
    try { setO(await api(`/api/orders/${id}/cancel`, { method: 'POST' })) } catch (e) { setErr(e.message) }
  }

  if (!o) return err ? <div className="err">{err}</div> : <p className="mute">Loading…</p>
  const idx = STEPS.findIndex(([s]) => s === o.status)
  const when = (s) => { const e = o.events.find((x) => x.status === s); return e ? new Date(e.at).toLocaleString('en-KE', { weekday: 'short', hour: '2-digit', minute: '2-digit' }) : '' }
  const pending = o.payment?.status === 'pending' && !o.paid

  return <>
    <h1>{o.code}</h1>
    {o.bill && !o.paid && <div className="card" style={{ background: '#fff6d6' }}>
      <b className="big">{ksh(o.bill.total)}</b>
      <p style={{ margin: '4px 0 10px' }}>Weighed at {o.weightKg ? `${o.weightKg} kg` : 'pickup'}. Pay to start washing.</p>
      {pending ? <div className="note"><span className="spin" style={{ borderColor: '#0002', borderTopColor: '#0a7fc4' }} />
        Check your phone and enter your M-Pesa PIN. This page updates on its own.
        {o.mpesaSimulated && <div className="mute">Test mode: payment confirms in a few seconds.</div>}</div>
        : <button className="btn pay" onClick={() => setSheet(true)}>Pay with M-Pesa</button>}
      {o.payment?.status === 'failed' && <div className="err">Payment didn’t go through: {o.payment.desc || 'try again'}.</div>}
    </div>}
    {o.paid && o.payment?.receipt && <div className="note" style={{ background: '#d7f5e5', color: '#075c31' }}>Paid {ksh(o.bill.total)} · M-Pesa receipt {o.payment.receipt}</div>}
    {err && <div className="err" role="alert">{err}</div>}

    {o.status === 'cancelled' ? <div className="card">This order was cancelled.</div> :
      <ul className="tl">{STEPS.map(([s, label], i) => <li key={s} className={i < idx ? 'done' : i === idx ? 'done now' : 'later'}>
        <span className="dot" /><div><b>{label}</b><div className="mute">{
          s === 'booked' ? `Pickup ${fmtDate(o.pickupDate)}, ${fmtSlot(o.slot)}` : when(s)}</div></div></li>)}</ul>}

    <div className="card">
      <div className="row"><span>Items</span><span style={{ textAlign: 'right' }}>{o.items.map(itemText).join(', ')}</span></div>
      <div className="row"><span>Address</span><span style={{ textAlign: 'right' }}>{o.place}, {o.area.name}, {o.area.county}</span></div>
      <div className="row"><span>Pickup pin</span><a href={mapLink(o.lat, o.lng)} target="_blank" rel="noopener noreferrer">View on map</a></div>
      <div className="row"><span>{o.bill ? 'Bill' : 'Estimate'}</span><b>{ksh(o.bill ? o.bill.total : o.estimate.total)}</b></div>
      <div className="row"><span>Payment</span>{payPill(o)}</div>
      {o.rider && <div className="row"><span>Rider</span><a href={`tel:+${o.rider.phone}`}>{o.rider.name} · 0{o.rider.phone.slice(3)}</a></div>}
    </div>
    {o.status === 'booked' && <button className="btn ghost" onClick={cancel}>Cancel this pickup</button>}

    {sheet && <div className="sheet" onClick={() => setSheet(false)}><div onClick={(e) => e.stopPropagation()}>
      <h2 style={{ marginTop: 0 }}>Pay {ksh(o.bill.total)} with M-Pesa</h2>
      <label htmlFor="payphone">M-Pesa phone number</label>
      <input id="payphone" type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
      <p className="mute">You’ll get a prompt on this phone. Enter your M-Pesa PIN to pay Laundry on Wheels.</p>
      {err && <div className="err">{err}</div>}
      <div className="btns"><button className="btn ghost" onClick={() => setSheet(false)}>Cancel</button>
        <button className="btn pay" onClick={pay} disabled={busy}>{busy ? 'Sending…' : 'Send prompt'}</button></div>
    </div></div>}
  </>
}
