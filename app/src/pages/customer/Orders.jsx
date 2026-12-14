import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtDate, ksh } from '../../api.js'
import { payPill, statusPill } from './Home.jsx'

export default function Orders() {
  const [rows, setRows] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => { api('/api/orders').then(setRows).catch((e) => setErr(e.message)) }, [])
  return <>
    <h1>My orders</h1>
    {err && <div className="err">{err}</div>}
    {rows && !rows.length && <div className="card">No orders yet. <Link to="/book">Book your first pickup</Link>.</div>}
    {rows?.map((o) => <Link key={o.id} to={`/orders/${o.id}`} className="card" style={{ display: 'block', color: 'inherit', textDecoration: 'none' }}>
      <div className="row"><b>{o.code}</b>{statusPill(o)}</div>
      <div className="mute">{fmtDate(o.pickupDate)} · {o.items.map((i) => i.name).join(', ')}</div>
      <div className="row" style={{ marginTop: 6 }}><span>{o.bill ? ksh(o.bill.total) : 'Bill after weighing'}</span>{payPill(o)}</div>
    </Link>)}
  </>
}
