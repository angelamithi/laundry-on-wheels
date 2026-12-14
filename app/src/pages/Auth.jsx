import { useState } from 'react'
import { api } from '../api.js'
import InstallBanner from '../InstallBanner.jsx'

export default function Auth({ onDone }) {
  const [mode, setMode] = useState('login')
  const [f, setF] = useState({ name: '', phone: '', password: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      const body = mode === 'login' ? { phone: f.phone, password: f.password } : f
      onDone(await api(`/api/auth/${mode === 'login' ? 'login' : 'signup'}`, { method: 'POST', body }))
    } catch (e2) { setErr(e2.message) } finally { setBusy(false) }
  }

  return (
    <div className="auth">
      <img src="/logo.webp" alt="Laundry on Wheels, pickup and delivery" />
      <p className="mute" style={{ textAlign: 'center', margin: 0 }}>Laundry pickup and delivery in Nairobi and Kiambu</p>
      <div className="tabs2" role="tablist">
        <button type="button" className={mode === 'login' ? 'on' : ''} onClick={() => setMode('login')}>Sign in</button>
        <button type="button" className={mode === 'signup' ? 'on' : ''} onClick={() => setMode('signup')}>Create account</button>
      </div>
      <form className="card" onSubmit={submit}>
        {mode === 'signup' && <>
          <label htmlFor="name">Your name</label>
          <input id="name" autoComplete="name" value={f.name} onChange={set('name')} required minLength={2} />
        </>}
        <label htmlFor="phone">Phone number (M-Pesa)</label>
        <input id="phone" type="tel" inputMode="tel" autoComplete="tel" placeholder="0712 345 678" value={f.phone} onChange={set('phone')} required />
        <label htmlFor="password">Password</label>
        <input id="password" type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={f.password} onChange={set('password')} required minLength={mode === 'signup' ? 8 : 1} />
        {mode === 'signup' && <p className="mute" style={{ margin: '6px 0 0' }}>At least 8 characters.</p>}
        {err && <div className="err" role="alert">{err}</div>}
        <button className="btn navy" style={{ marginTop: 14 }} disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
        <p className="mute" style={{ margin: '12px 0 0', textAlign: 'center' }}>Riders: sign in with the phone number and password from your manager.</p>
      </form>
      <InstallBanner />
    </div>
  )
}
