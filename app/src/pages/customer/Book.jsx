import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, fmtDate, fmtSlot, ksh, mapLink } from '../../api.js'
import { getPosition, isNative } from '../../native.js'

const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent)

export default function Book() {
  const nav = useNavigate()
  const [cat, setCat] = useState(null)
  const [cart, setCart] = useState({})
  const [loc, setLoc] = useState(null) // {lat, lng, acc, area}
  const [locState, setLocState] = useState('idle') // idle | asking | denied | error
  const [locMsg, setLocMsg] = useState('')
  const [place, setPlace] = useState('')
  const [notes, setNotes] = useState('')
  const [days, setDays] = useState([])
  const [day, setDay] = useState('')
  const [slot, setSlot] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => { api('/api/catalog').then(setCat).catch((e) => setErr(e.message)) }, [])
  useEffect(() => {
    if (!loc) return
    api(`/api/slots?area_id=${loc.area.id}`).then((r) => {
      setDays(r.days)
      const first = r.days.find((d) => d.slots.some((x) => x.left > 0))
      setDay(first?.date || ''); setSlot('')
    }).catch((e) => setErr(e.message))
  }, [loc])

  const est = useMemo(() => {
    if (!cat) return { sub: 0, fee: 0, total: 0 }
    const sub = Object.entries(cart).reduce((t, [id, q]) => t + cat.services.find((s) => s.id === +id).price * q, 0)
    const fee = sub === 0 || sub >= cat.freeDeliveryOver ? 0 : cat.deliveryFee
    return { sub, fee, total: sub + fee }
  }, [cart, cat])

  const bump = (s, dir) => setCart((c) => {
    const q = (c[s.id] || 0) + dir * s.step
    const n = { ...c }; if (q > 0) n[s.id] = q; else delete n[s.id]; return n
  })

  const getLocation = async () => {
    setErr(''); setLocMsg(''); setLocState('asking')
    let pos
    try { pos = await getPosition() } catch (e) {
      setLocState(e.code === 'denied' ? 'denied' : 'error'); setLocMsg(e.code === 'denied' ? '' : e.message); return
    }
    try {
      const r = await api('/api/locate', { method: 'POST', body: { lat: pos.lat, lng: pos.lng } })
      setLoc({ lat: pos.lat, lng: pos.lng, acc: Math.round(pos.accuracy), area: r.area }); setLocState('idle')
      if (pos.accuracy > 200) setLocMsg('Your location is not precise. Go outside or near a window, turn on GPS (high accuracy), then tap Update.')
    } catch (e) { setLocState('error'); setLocMsg(e.message) }
  }

  const canBook = loc && loc.acc <= 200 && est.sub > 0 && day && slot && place.trim().length >= 3
  const book = async () => {
    setErr(''); setBusy(true)
    try {
      const o = await api('/api/orders', { method: 'POST', body: {
        area_id: loc.area.id, place, lat: loc.lat, lng: loc.lng, accuracy_m: loc.acc, pickup_date: day, slot, notes,
        items: Object.entries(cart).map(([id, qty]) => ({ service_id: +id, qty })) } })
      nav(`/orders/${o.id}`, { replace: true })
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  if (!cat) return <>{err ? <div className="err">{err}</div> : <p className="mute">Loading…</p>}</>
  const dayObj = days.find((d) => d.date === day)

  return <>
    <h1>Book a pickup</h1>
    <h2 style={{ marginTop: 0 }}>1. What are we washing?</h2>
    <div className="card">
      {cat.services.map((s) => <div className="svc" key={s.id}>
        <div><b>{s.name}</b><div className="mute">{ksh(s.price)} per {s.unit}{s.unit === 'kg' ? ' · your estimate' : ''}</div></div>
        <div className="step">
          <button type="button" onClick={() => bump(s, -1)} aria-label={`Less ${s.name}`}>−</button>
          <span aria-live="polite">{cart[s.id] || 0}</span>
          <button type="button" onClick={() => bump(s, 1)} aria-label={`More ${s.name}`}>+</button>
        </div>
      </div>)}
    </div>

    <h2>2. Your exact pickup location</h2>
    {!loc ? <div className="card loc">
      <b>Location is required for pickup</b>
      <p className="mute" style={{ margin: '4px 0 12px' }}>We save your exact GPS pin so the rider comes to your gate, block or door. We serve Nairobi and Kiambu counties.</p>
      <button className="btn blue" onClick={getLocation} disabled={locState === 'asking'}>
        {locState === 'asking' ? <><span className="spin" />Finding you…</> : 'Share my exact location'}</button>
      {locState === 'denied' && <div className="note">
        <b>Location is turned off for this app.</b><br />
        {isNative ? 'Open Settings › Apps › Laundry on Wheels › Permissions › Location › Allow while using the app. Also turn on Location in quick settings.'
          : isIOS ? 'On iPhone: Settings › Privacy & Security › Location Services: turn it on, then allow Safari Websites (or this app) “While Using”.'
          : 'On Android: tap the lock or ⓘ next to the address (or long-press the app icon › App info) › Permissions › Location › Allow. Also turn on Location in quick settings.'}
        <br />Then tap the button again.</div>}
      {locMsg && <div className="err">{locMsg}</div>}
    </div> : <div className="card loc set">
      <div className="row"><b>Pickup pin saved</b><span className="pill ok">Location on</span></div>
      <div className="mute">{loc.area.name}, {loc.area.county} County · accurate to about {loc.acc} m</div>
      {locMsg && <div className="note">{locMsg}</div>}
      <div className="btns"><a className="btn ghost" href={mapLink(loc.lat, loc.lng)} target="_blank" rel="noopener noreferrer">Check on map</a>
        <button className="btn ghost" onClick={getLocation}>Update</button></div>
    </div>}
    <label htmlFor="place">House, building or gate details</label>
    <input id="place" value={place} onChange={(e) => setPlace(e.target.value)} placeholder="e.g. Riverside Apts, Block C, House 4" maxLength={200} />
    <label htmlFor="notes">Notes for the rider (optional)</label>
    <textarea id="notes" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="e.g. Call when at the gate" maxLength={300} />

    {loc && <>
      <h2>3. Pickup day and time</h2>
      <p className="mute" style={{ marginTop: 0 }}>Pickups in {loc.area.name} (zone {loc.area.zone}) run on these days.</p>
      <div className="chips">{days.map((d) => <button key={d.date} className={d.date === day ? 'on' : ''}
        disabled={!d.slots.some((x) => x.left > 0)} onClick={() => { setDay(d.date); setSlot('') }}>{fmtDate(d.date)}</button>)}</div>
      {dayObj && <div className="chips" style={{ marginTop: 8 }}>{dayObj.slots.map((x) => <button key={x.slot}
        className={x.slot === slot ? 'on' : ''} disabled={x.left === 0} onClick={() => setSlot(x.slot)}>
        {fmtSlot(x.slot)}{x.left === 0 ? ' · full' : ''}</button>)}</div>}
    </>}

    <div className="card" style={{ marginTop: 16 }}>
      <div className="row"><span>Estimate</span><b>{ksh(est.sub)}</b></div>
      <div className="row"><span>Pickup & delivery</span><b>{est.fee ? ksh(est.fee) : 'Free'}</b></div>
      <div className="row" style={{ fontSize: 18, marginTop: 6 }}><b>Estimated total</b><b>{ksh(est.total)}</b></div>
      <p className="mute" style={{ margin: '8px 0 0' }}>The rider weighs your bag at the door. You then pay the final bill by M-Pesa.</p>
    </div>
    {err && <div className="err" role="alert">{err}</div>}
    <button className="btn navy" disabled={!canBook || busy} onClick={book}>
      {busy ? 'Booking…' : !loc ? 'Share your location to continue' : !est.sub ? 'Add what we are washing' : !place.trim() ? 'Add house or building details' : !slot ? 'Choose a pickup time' : `Book pickup for ${fmtDate(day)}`}
    </button>
  </>
}
