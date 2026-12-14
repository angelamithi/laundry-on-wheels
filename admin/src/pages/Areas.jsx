import { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function Areas() {
  const [rows, setRows] = useState([])
  const [err, setErr] = useState('')
  useEffect(() => { api('/api/admin/areas').then(setRows).catch((e) => setErr(e.message)) }, [])
  const counties = [...new Set(rows.map((r) => r.county))]
  return <>
    <h1>Service areas</h1>
    <p className="mute">Customers can only book when their GPS location is within about 10 km of one of these areas. Each zone has fixed pickup days so riders can batch their routes.</p>
    {err && <div className="err">{err}</div>}
    <div className="two">{counties.map((c) => <div className="box" key={c}><h2>{c} County</h2>
      <table><thead><tr><th>Area</th><th>Zone</th><th>Pickup days</th></tr></thead>
        <tbody>{rows.filter((r) => r.county === c).map((r) => <tr key={r.id}><td>{r.name}</td><td>{r.zone}</td><td>{r.pickupDays.join(', ')}</td></tr>)}</tbody></table>
    </div>)}</div>
  </>
}
