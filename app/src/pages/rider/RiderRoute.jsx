import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtDate, fmtSlot } from '../../api.js'

const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }

export default function RiderRoute() {
  const [day, setDay] = useState(today())
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    const load = () => api(`/api/rider/stops?day=${day}`).then(setData).catch((e) => setErr(e.message))
    load()
    const t = setInterval(load, 60000)
    window.addEventListener('focus', load)
    return () => { clearInterval(t); window.removeEventListener('focus', load) }
  }, [day])

  const stops = data?.stops || []
  const pickups = stops.filter((s) => s.status === 'booked').length
  return <>
    <h1>Route</h1>
    <div className="hero">
      <small>{fmtDate(day)}</small>
      <b>{pickups} pickup{pickups === 1 ? '' : 's'} · {stops.length - pickups} deliver{stops.length - pickups === 1 ? 'y' : 'ies'}</b>
      <label htmlFor="day" style={{ color: '#fff' }}>Show pickups for</label>
      <input id="day" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
    </div>
    {err && <div className="err">{err}</div>}
    <h2>Stops</h2>
    {data && !stops.length && <div className="card">No stops for this day.</div>}
    {stops.map((o, i) => <Link key={o.id} to={`/stop/${o.id}`} className="card" style={{ display: 'block', color: 'inherit', textDecoration: 'none' }}>
      <div className="row"><b>{i + 1}. {o.customer.name}</b>
        <span className={'pill ' + (o.status === 'booked' ? 'due' : 'go')}>{o.status === 'booked' ? 'Pickup' : o.status === 'ready' ? 'Delivery' : 'On the way'}</span></div>
      <div className="mute">{o.area.name}, {o.area.county} · {o.place}</div>
      <div className="mute">{o.status === 'booked' ? fmtSlot(o.slot) : o.paid ? 'Paid' : 'Not paid yet'} · {o.code}</div>
    </Link>)}
  </>
}
