import { useEffect, useState } from 'react'
import { api } from '../api.js'

const ZONES = { A: 'Kilimani, Westlands', B: 'Thika Rd, Ruiru', C: 'Ruaka, Kiambu Town', D: 'South B, Langata, Karen', E: 'Thika, Juja, Kikuyu, Limuru' }

function ZonePicker({ value, onChange }) {
  return <div className="zones">{Object.entries(ZONES).map(([z, names]) => <label key={z} title={names}>
    <input type="checkbox" checked={value.includes(z)} onChange={(e) => onChange(e.target.checked ? [...value, z] : value.filter((x) => x !== z))} />{z}</label>)}</div>
}

export default function Riders() {
  const [rows, setRows] = useState([])
  const [f, setF] = useState({ name: '', phone: '', password: '', zones: [] })
  const [err, setErr] = useState('')
  const [ok, setOk] = useState('')
  useEffect(() => { api('/api/admin/riders').then(setRows).catch((e) => setErr(e.message)) }, [])

  const add = async (e) => {
    e.preventDefault(); setErr(''); setOk('')
    try {
      const r = await api('/api/admin/riders', { method: 'POST', body: f })
      setRows([...rows, r]); setOk(`${r.name} can now sign in to the app with ${f.phone} and the password you set.`)
      setF({ name: '', phone: '', password: '', zones: [] })
    } catch (e2) { setErr(e2.message) }
  }
  const patch = async (r, body) => {
    setErr('')
    try { const n = await api(`/api/admin/riders/${r.id}`, { method: 'PATCH', body }); setRows(rows.map((x) => x.id === n.id ? n : x)) }
    catch (e) { setErr(e.message) }
  }
  const reset = (r) => {
    const pw = window.prompt(`New password for ${r.name} (8+ characters)`)
    if (pw) patch(r, { password: pw }).then(() => setOk(`Password changed for ${r.name}.`))
  }

  return <>
    <h1>Riders</h1>
    <p className="mute">Riders use the same app as customers. They sign in with the phone number and password you set here and see the pickups and deliveries in their zones.</p>
    {err && <div className="err" role="alert">{err}</div>}
    {ok && <div className="okmsg" role="status">{ok}</div>}
    <div className="two">
      <div className="box scroll"><h2>Team</h2><table>
        <thead><tr><th>Rider</th><th>Zones</th><th>Status</th><th /></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.id}>
          <td><b>{r.name}</b><div className="mute">0{r.phone.slice(3)}</div></td>
          <td><ZonePicker value={r.zones} onChange={(z) => patch(r, { zones: z })} /></td>
          <td><span className={`pill ${r.active ? 'ok' : 'bad'}`}>{r.active ? 'Active' : 'Off'}</span></td>
          <td><button className="btn ghost sm" onClick={() => patch(r, { active: !r.active })}>{r.active ? 'Switch off' : 'Switch on'}</button>{' '}
            <button className="btn ghost sm" onClick={() => reset(r)}>Reset password</button></td>
        </tr>)}</tbody></table>
        {!rows.length && <p className="mute">No riders yet.</p>}
      </div>
      <form className="box" onSubmit={add}><h2>Add a rider</h2>
        <label htmlFor="rn">Name</label><input id="rn" style={{ width: '100%' }} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
        <label htmlFor="rp">Phone number</label><input id="rp" style={{ width: '100%' }} type="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} required />
        <label htmlFor="rw">Password (8+ characters)</label><input id="rw" style={{ width: '100%' }} type="text" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required minLength={8} />
        <label>Zones</label><ZonePicker value={f.zones} onChange={(z) => setF({ ...f, zones: z })} />
        <p className="mute">{Object.entries(ZONES).map(([z, n]) => `${z}: ${n}`).join(' · ')}</p>
        <button className="btn navy">Add rider</button>
      </form>
    </div>
  </>
}
