import { useEffect, useState } from 'react'
import { api, ksh } from '../api.js'

export default function Prices() {
  const [rows, setRows] = useState([])
  const [draft, setDraft] = useState({})
  const [err, setErr] = useState('')
  const [ok, setOk] = useState('')
  useEffect(() => { api('/api/admin/services').then(setRows).catch((e) => setErr(e.message)) }, [])

  const save = async (s, body) => {
    setErr(''); setOk('')
    try {
      const n = await api(`/api/admin/services/${s.id}`, { method: 'PATCH', body })
      setRows(rows.map((x) => x.id === n.id ? n : x)); setDraft({ ...draft, [s.id]: undefined })
      setOk(`${n.name}: ${ksh(n.price)} per ${n.unit}${n.active ? '' : ' (hidden from customers)'}`)
    } catch (e) { setErr(e.message) }
  }

  return <>
    <h1>Prices</h1>
    <p className="mute">New prices apply to new bookings. Orders already booked keep the price they were booked at.</p>
    {err && <div className="err" role="alert">{err}</div>}
    {ok && <div className="okmsg" role="status">{ok}</div>}
    <div className="box scroll"><table>
      <thead><tr><th>Service</th><th>Unit</th><th>Price (KES)</th><th>Turnaround</th><th>Shown to customers</th></tr></thead>
      <tbody>{rows.map((s) => <tr key={s.id}>
        <td><b>{s.name}</b></td><td>per {s.unit}</td>
        <td><form onSubmit={(e) => { e.preventDefault(); save(s, { price: +(draft[s.id] ?? s.price) }) }} style={{ display: 'flex', gap: 6 }}>
          <input aria-label={`Price for ${s.name}`} type="number" min="0" step="10" style={{ width: 110 }} value={draft[s.id] ?? s.price} onChange={(e) => setDraft({ ...draft, [s.id]: e.target.value })} />
          {draft[s.id] !== undefined && +draft[s.id] !== s.price && <button className="btn sm">Save</button>}</form></td>
        <td>{s.turnaroundHours} hours</td>
        <td><button className="btn ghost sm" onClick={() => save(s, { active: !s.active })}>{s.active ? 'Yes · hide' : 'No · show'}</button></td>
      </tr>)}</tbody></table></div>
  </>
}
