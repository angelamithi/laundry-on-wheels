import { useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { session } from './api.js'
import Auth from './pages/Auth.jsx'
import Home from './pages/customer/Home.jsx'
import Book from './pages/customer/Book.jsx'
import Orders from './pages/customer/Orders.jsx'
import OrderDetail from './pages/customer/OrderDetail.jsx'
import Account from './pages/Account.jsx'
import RiderRoute from './pages/rider/RiderRoute.jsx'
import Stop from './pages/rider/Stop.jsx'
import InstallBanner from './InstallBanner.jsx'

const icon = (d) => <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
const I = {
  home: icon(<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />),
  plus: icon(<><circle cx="12" cy="12" r="9" /><path d="M12 8v8M8 12h8" /></>),
  list: icon(<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />),
  user: icon(<><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>),
  map: icon(<><path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z" /><path d="M9 4v14M15 6v14" /></>),
}

export default function App() {
  const [s, setS] = useState(session.get())
  const nav = useNavigate()
  useEffect(() => {
    const out = () => { setS(null); nav('/') }
    window.addEventListener('low-logout', out)
    return () => window.removeEventListener('low-logout', out)
  }, [nav])

  const signIn = (data) => { session.set(data); setS(data); nav('/') }
  const signOut = () => { session.set(null); setS(null); nav('/') }

  if (!s) return <Auth onDone={signIn} />
  const rider = s.user.role === 'rider' || s.user.role === 'admin'
  const tabs = rider
    ? [['/', 'Route', I.map], ['/account', 'Account', I.user]]
    : [['/', 'Home', I.home], ['/book', 'Book', I.plus], ['/orders', 'Orders', I.list], ['/account', 'Account', I.user]]

  return (
    <div className="shell">
      <header className="top">
        <img src="/logo.webp" alt="Laundry on Wheels" />
        <div className="who">{rider ? 'Rider' : 'Hello'}<br /><b>{s.user.name.split(' ')[0]}</b></div>
      </header>
      <main className="scr">
        <InstallBanner />
        <Routes>
          {rider ? <>
            <Route path="/" element={<RiderRoute />} />
            <Route path="/stop/:id" element={<Stop />} />
          </> : <>
            <Route path="/" element={<Home user={s.user} />} />
            <Route path="/book" element={<Book />} />
            <Route path="/orders" element={<Orders />} />
            <Route path="/orders/:id" element={<OrderDetail user={s.user} />} />
          </>}
          <Route path="/account" element={<Account user={s.user} onSignOut={signOut} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <nav className="nav" aria-label="Main"><div>
        {tabs.map(([to, label, ic]) => <NavLink key={to} to={to} end={to === '/'}>{ic}{label}</NavLink>)}
      </div></nav>
    </div>
  )
}
