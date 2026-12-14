import { useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { api, session } from './api.js'
import Overview from './pages/Overview.jsx'
import Orders from './pages/Orders.jsx'
import Riders from './pages/Riders.jsx'
import Prices from './pages/Prices.jsx'
import Areas from './pages/Areas.jsx'

function Login({ onDone }) {
  const [f, setF] = useState({ phone: '', password: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      const r = await api('/api/auth/login', { method: 'POST', body: f })
      if (r.user.role !== 'admin') { setErr('This account is not an admin account.'); return }
      session.set(r); onDone(r)
    } catch (e2) { setErr(e2.message) } finally { setBusy(false) }
  }
  return <div className="login"><form onSubmit={submit}>
    <img src="/logo.webp" alt="Laundry on Wheels" />
    <h1 style={{ fontSize: 22, textAlign: 'center' }}>Admin dashboard</h1>
    <label htmlFor="phone">Phone number</label>
    <input id="phone" style={{ width: '100%' }} type="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} required />
    <label htmlFor="pw">Password</label>
    <input id="pw" style={{ width: '100%' }} type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required />
    {err && <div className="err" role="alert">{err}</div>}
    <button className="btn navy" style={{ width: '100%', marginTop: 14 }} disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
  </form></div>
}

export default function App() {
  const [s, setS] = useState(session.get())
  useEffect(() => {
    const out = () => setS(null)
    window.addEventListener('low-logout', out)
    return () => window.removeEventListener('low-logout', out)
  }, [])
  if (!s || s.user.role !== 'admin') return <Login onDone={setS} />
  const links = [['/', 'Overview'], ['/orders', 'Orders'], ['/riders', 'Riders'], ['/prices', 'Prices'], ['/areas', 'Areas']]
  return <div className="layout">
    <aside>
      <div className="logo"><img src="/logo.webp" alt="Laundry on Wheels" /></div>
      <nav>{links.map(([to, l]) => <NavLink key={to} to={to} end={to === '/'}>{l}</NavLink>)}</nav>
      <div className="me">Signed in as {s.user.name}<br /><button onClick={() => { session.set(null); setS(null) }}>Sign out</button></div>
    </aside>
    <main>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/orders" element={<Orders />} />
        <Route path="/riders" element={<Riders />} />
        <Route path="/prices" element={<Prices />} />
        <Route path="/areas" element={<Areas />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </main>
  </div>
}
