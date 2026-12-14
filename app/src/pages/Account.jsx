export default function Account({ user, onSignOut }) {
  const phone = '0' + user.phone.slice(3)
  return <>
    <h1>Account</h1>
    <div className="card"><b>{user.name}</b><div className="mute">{phone} · {user.role === 'customer' ? 'Customer' : 'Rider'}</div>
      {user.role === 'rider' && <div className="mute">Zones: {user.zones.join(', ') || 'none yet. Ask your manager'}</div>}
    </div>
    <div className="card"><div className="row"><b>Location services</b><span className="pill go">Required</span></div>
      <p className="mute" style={{ margin: '4px 0 0' }}>{user.role === 'customer'
        ? 'Each pickup saves your exact GPS pin so the rider finds your door. If you turned location off, allow it for this app in your phone settings.'
        : 'Directions open each customer’s pin in Google Maps.'}</p>
    </div>
    {user.role === 'customer' && <div className="card"><b>Prices and service areas</b>
      <p className="mute" style={{ margin: '4px 0 0' }}>We serve Nairobi and Kiambu counties. Free pickup and delivery over KES 1,500, 48-hour turnaround for most services.</p></div>}
    <button className="btn ghost" onClick={onSignOut}>Sign out</button>
  </>
}
