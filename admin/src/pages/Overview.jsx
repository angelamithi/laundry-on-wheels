import { useEffect, useState } from 'react'
import { api, ksh } from '../api.js'

const QUESTIONS = ['Which area is growing fastest?', 'Should I add another rider yet?',
  'Which service earns the most per order?', 'How is Kiambu doing compared with Nairobi?', 'Which days are busiest?']

const Bars = ({ rows, fmt = (n) => n }) => {
  const mx = Math.max(1, ...rows.map((r) => r[1]))
  return <div className="bars">{rows.map(([l, n]) => <div key={l}><span>{l}</span><i style={{ width: `${(n / mx) * 100}%` }} /><b>{fmt(n)}</b></div>)}</div>
}

export default function Overview() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [ins, setIns] = useState(null)
  const [insBusy, setInsBusy] = useState(false)
  const [q, setQ] = useState('')
  const [ans, setAns] = useState(null)
  const [askBusy, setAskBusy] = useState(false)

  useEffect(() => { api('/api/admin/summary').then(setD).catch((e) => setErr(e.message)) }, [])

  const analyse = async () => {
    setInsBusy(true); setErr('')
    try { setIns(await api('/api/admin/insights', { method: 'POST' })) } catch (e) { setErr(e.message) } finally { setInsBusy(false) }
  }
  const ask = async (question) => {
    const text = (question ?? q).trim(); if (text.length < 3) return
    setQ(text); setAskBusy(true); setAns(null)
    try { setAns(await api('/api/admin/ask', { method: 'POST', body: { question: text } })) }
    catch (e) { setAns({ answer: e.message }) } finally { setAskBusy(false) }
  }

  if (!d) return err ? <div className="err">{err}</div> : <p className="mute">Loading…</p>
  const kiambu = d.counties.find((c) => c.county === 'Kiambu')
  return <>
    <h1>Overview</h1>
    <div className="kpis">
      <div className="kpi hi"><b>{d.openOrders}</b><span>Open orders now</span></div>
      <div className="kpi"><b>{ksh(d.revenueKES)}</b><span>Revenue, last 4 weeks</span></div>
      <div className="kpi"><b>{d.totalOrders}</b><span>Orders, last 4 weeks</span></div>
      <div className="kpi"><b>{ksh(d.avgOrderKES)}</b><span>Average order</span></div>
      <div className="kpi"><b>{ksh(d.unpaid.KES)}</b><span>Awaiting payment ({d.unpaid.orders})</span></div>
    </div>

    <section className="box ai" aria-labelledby="ai-h">
      <div className="row"><h2 id="ai-h" style={{ margin: 0 }}>AI insights</h2>
        <span className="mute">Reads totals for the last 4 weeks. No customer names or numbers are sent.</span></div>
      {ins ? <>
        <div className="ins-grid">{ins.insights.map((x, i) => <div className="ins" key={i}><b>{x.title}</b><p>{x.detail}</p><p className="act">Next step: {x.action}</p></div>)}</div>
        {ins.source === 'rules' && <p className="mute">Automatic summary. Add an ANTHROPIC_API_KEY on the server for AI-written insights.</p>}
      </> : <p>Growth by area and county, best services, repeat customers, rider capacity and unpaid bills, with a next step for each.</p>}
      <button className="btn" onClick={analyse} disabled={insBusy}>{insBusy ? 'Analysing…' : ins ? 'Analyse again' : 'Analyse my data'}</button>
      <label htmlFor="q">Ask a question about your business</label>
      <form className="row" style={{ flexWrap: 'nowrap' }} onSubmit={(e) => { e.preventDefault(); ask() }}>
        <input id="q" style={{ flex: 1, color: '#0b2233' }} value={q} maxLength={500} onChange={(e) => setQ(e.target.value)} placeholder="e.g. Which area should I target next month?" />
        <button className="btn" disabled={askBusy}>{askBusy ? 'Thinking…' : 'Ask'}</button>
      </form>
      <div className="chips">{QUESTIONS.map((x) => <button key={x} onClick={() => ask(x)} disabled={askBusy}>{x}</button>)}</div>
      {ans && <div className="answer" aria-live="polite">{ans.answer}</div>}
    </section>
    {err && <div className="err">{err}</div>}

    <div className="two">
      <div className="box"><h2>Revenue by week</h2><Bars rows={d.weeks.map((w) => [w.week, w.revenueKES])} fmt={ksh} />
        <h2 style={{ marginTop: 18 }}>Orders by county</h2><Bars rows={d.counties.map((c) => [c.county, c.orders])} />
        {kiambu && d.totalOrders > 0 && <p className="mute">Kiambu is {Math.round((kiambu.orders / d.totalOrders) * 100)}% of orders.</p>}</div>
      <div className="box"><h2>Top areas</h2><Bars rows={d.areas.slice(0, 8).map((a) => [a.area, a.orders])} />
        <h2 style={{ marginTop: 18 }}>Orders by service</h2><Bars rows={d.services.map((s) => [s.service, s.orders])} /></div>
      <div className="box"><h2>Pickups by weekday</h2><Bars rows={Object.entries(d.ordersByWeekday)} />
        <p className="mute">{d.repeatCustomers} of {d.customers} customers ordered more than once · {d.activeRiders} active rider(s) · average {d.avgKg} kg per order</p></div>
    </div>
  </>
}
