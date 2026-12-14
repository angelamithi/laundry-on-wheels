import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtDate, ksh, STATUS } from '../../api.js'

export const statusPill = (o) => o.status === 'delivered' ? <span className="pill ok">Delivered</span>
  : o.status === 'cancelled' ? <span className="pill bad">Cancelled</span>
  : <span className={'pill ' + (o.status === 'booked' ? '' : 'go')}>{STATUS[o.status]}</span>
export const payPill = (o) => o.paid ? <span className="pill ok">Paid</span>
  : o.bill ? <span className="pill due">Payment due</span> : <span className="pill">Pay after weighing</span>

export default function Home({ user }) {
  const [cat, setCat] = useState(null)
  const [orders, setOrders] = useState([])
  const [err, setErr] = useState('')
  useEffect(() => {
    api('/api/catalog').then(setCat).catch((e) => setErr(e.message))
    api('/api/orders').then(setOrders).catch(() => {})
  }, [])
  const active = orders.filter((o) => !['delivered', 'cancelled'].includes(o.status))

  return <>
    <h1>Habari, {user.name.split(' ')[0]}</h1>
    <div className="hero">
      <small>Nairobi and Kiambu counties</small>
      <b>We collect from your door and bring it back fresh in 48 hours</b>
      <Link className="btn" to="/book">Book a pickup</Link>
    </div>
    {err && <div className="err">{err}</div>}
    {active.length > 0 && <h2>Your orders</h2>}
    {active.map((o) => <Link key={o.id} to={`/orders/${o.id}`} className="card" style={{ display: 'block', color: 'inherit', textDecoration: 'none' }}>
      <div className="row"><b>{o.code}</b>{statusPill(o)}</div>
      <div className="mute">Pickup {fmtDate(o.pickupDate)} · {o.area.name}</div>
      <div className="row" style={{ marginTop: 6 }}><span>{o.bill ? ksh(o.bill.total) : 'Bill after weighing'}</span>{payPill(o)}</div>
    </Link>)}
    {cat && <>
      <h2>Prices</h2>
      <div className="card">
        {cat.services.map((s) => <div className="row" key={s.id} style={{ padding: '5px 0' }}><span>{s.name}</span><b>{ksh(s.price)}/{s.unit}</b></div>)}
        <p className="mute" style={{ margin: '8px 0 0' }}>Free pickup and delivery over {ksh(cat.freeDeliveryOver)}, otherwise {ksh(cat.deliveryFee)}.</p>
      </div>
    </>}
  </>
}
