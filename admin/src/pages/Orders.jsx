import { useCallback, useEffect, useState } from 'react'
import { api, apiBlob, fmtDate, fmtSlot, itemText, ksh, mapLink, STATUS } from '../api.js'

const pill = (o) => o.status === 'delivered' ? 'ok' : o.status === 'cancelled' ? 'bad' : o.status === 'booked' ? '' : 'go'

export default function Orders() {
  const [rows, setRows] = useState(null)
  const [riders, setRiders] = useState([])
  const [f, setF] = useState({ status: 'open', county: '', q: '' })
  const [err, setErr] = useState('')
  const [photo, setPhoto] = useState(null)

  const load = useCallback(() => {
    const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v))
    api(`/api/admin/orders?${p}`).then(setRows).catch((e) => setErr(e.message))
  }, [f])
  useEffect(() => { load() }, [load])
  useEffect(() => { api('/api/admin/riders').then(setRiders).catch(() => {}) }, [])

  const patch = async (o, body) => {
    setErr('')
    try { const r = await api(`/api/admin/orders/${o.id}`, { method: 'PATCH', body }); setRows((rs) => rs.map((x) => x.id === r.id ? r : x)) }
    catch (e) { setErr(`${o.code}: ${e.message}`) }
  }
  const markPaid = async (o) => {
    try { const r = await api(`/api/admin/orders/${o.id}/mark-paid`, { method: 'POST' }); setRows((rs) => rs.map((x) => x.id === r.id ? r : x)) }
    catch (e) { setErr(`${o.code}: ${e.message}`) }
  }
  const showPhoto = async (o) => {
    try { setPhoto(URL.createObjectURL(await apiBlob(`/api/admin/orders/${o.id}/photo`))) } catch { setErr('Could not load the photo') }
  }

  return <>
    <h1>Orders</h1>
    <form className="filters" onSubmit={(e) => { e.preventDefault(); load() }}>
      <div><label htmlFor="st">Status</label><select id="st" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
        <option value="open">Open (not delivered)</option><option value="">All</option>
        {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
      <div><label htmlFor="co">County</label><select id="co" value={f.county} onChange={(e) => setF({ ...f, county: e.target.value })}>
        <option value="">Nairobi and Kiambu</option><option>Nairobi</option><option>Kiambu</option></select></div>
      <div><label htmlFor="q">Search</label><input id="q" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder="Order, name, phone or area" /></div>
      <button className="btn ghost">Refresh</button>
    </form>
    {err && <div className="err" role="alert">{err}</div>}
    <div className="box scroll"><table>
      <thead><tr><th>Order</th><th>Customer</th><th>Area</th><th>Items</th><th>Bill</th><th>Payment</th><th>Rider</th><th>Status</th></tr></thead>
      <tbody>{rows?.map((o) => <tr key={o.id}>
        <td><b>{o.code}</b><div className="mute">{fmtDate(o.pickupDate)}, {fmtSlot(o.slot)}</div></td>
        <td>{o.customer.name}<div className="mute">0{o.customer.phone.slice(3)}</div></td>
        <td>{o.area.name}<div className="mute">{o.area.county} · zone {o.area.zone} · <a href={mapLink(o.lat, o.lng)} target="_blank" rel="noopener noreferrer">GPS pin</a></div>
          <div className="mute">{o.place}</div></td>
        <td>{o.items.map(itemText).join(', ')}{o.weightKg && <div className="mute">Weighed {o.weightKg} kg</div>}
          {o.riderNote && <div className="mute">Rider: {o.riderNote}</div>}
          {o.hasPhoto && <button className="btn ghost sm" onClick={() => showPhoto(o)}>Photo</button>}</td>
        <td>{o.bill ? ksh(o.bill.total) : <span className="mute">est. {ksh(o.estimate.total)}</span>}</td>
        <td>{o.paid ? <span className="pill ok">Paid</span> : o.bill ? <><span className="pill due">Due</span><br />
          <button className="btn ghost sm" style={{ marginTop: 4 }} onClick={() => markPaid(o)} title="Use when the customer paid the till directly">Mark paid</button></> : <span className="mute">After weighing</span>}
          {o.payment?.receipt && <div className="mute">{o.payment.receipt}</div>}</td>
        <td><select aria-label={`Rider for ${o.code}`} value={o.riderId || ''} onChange={(e) => patch(o, e.target.value ? { rider_id: +e.target.value } : { unassign: true })}>
          <option value="">Any rider in zone</option>{riders.filter((r) => r.active).map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></td>
        <td><span className={`pill ${pill(o)}`}>{STATUS[o.status]}</span><br />
          <select aria-label={`Status of ${o.code}`} style={{ marginTop: 6 }} value={o.status} onChange={(e) => patch(o, { status: e.target.value })}>
            {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
      </tr>)}</tbody></table>
      {rows && !rows.length && <p className="mute">No orders match.</p>}
    </div>
    {photo && <div className="lightbox" onClick={() => { URL.revokeObjectURL(photo); setPhoto(null) }}><img src={photo} alt="Bag photo from pickup" /></div>}
  </>
}
