import { useEffect, useState } from 'react'
import { isNative } from './native.js'

const standalone = () => window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true
const isIOS = () => /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)

// Android/Chrome: offers the real install prompt. iPhone: explains Share → Add to Home Screen.
export default function InstallBanner() {
  const [evt, setEvt] = useState(null)
  const [hidden, setHidden] = useState(() => {
    try { return standalone() || localStorage.getItem('low.installHidden') === '1' } catch { return standalone() }
  })
  const [iosHelp, setIosHelp] = useState(false)

  useEffect(() => {
    const h = (e) => { e.preventDefault(); setEvt(e) }
    window.addEventListener('beforeinstallprompt', h)
    window.addEventListener('appinstalled', () => setHidden(true))
    return () => window.removeEventListener('beforeinstallprompt', h)
  }, [])

  const hide = () => { setHidden(true); try { localStorage.setItem('low.installHidden', '1') } catch { /* ignore */ } }
  if (isNative || hidden || (!evt && !isIOS())) return null

  const install = async () => {
    if (evt) { evt.prompt(); const r = await evt.userChoice; if (r.outcome === 'accepted') setHidden(true); setEvt(null) }
    else setIosHelp(true)
  }

  return <>
    <div className="install">
      <p>Install the app on your phone for quicker booking.</p>
      <button onClick={install}>Install</button>
      <button className="x" onClick={hide} aria-label="Hide">✕</button>
    </div>
    {iosHelp && <div className="sheet" onClick={() => setIosHelp(false)}><div onClick={(e) => e.stopPropagation()}>
      <h2 style={{ marginTop: 0 }}>Install on iPhone</h2>
      <ol>
        <li>Open this page in <b>Safari</b>.</li>
        <li>Tap the <b>Share</b> button (the square with an arrow).</li>
        <li>Scroll down and tap <b>Add to Home Screen</b>, then <b>Add</b>.</li>
      </ol>
      <button className="btn" onClick={() => setIosHelp(false)}>Got it</button>
    </div></div>}
  </>
}
