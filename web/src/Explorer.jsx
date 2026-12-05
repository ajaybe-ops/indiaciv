import { useEffect, useMemo, useState } from 'react'
import { fmt, compactPeople, EXPLORER_METRICS, STATE_METRICS } from './lib.js'

const D_COLS = [
  ['name', 'District'], ['state', 'State'], ['pop', 'Population'], ['density', 'Density'],
  ['literacy', 'Literacy'], ['urban_share', 'Urban'], ['gsdp_pc', 'GSDP/person'],
  ['mpi', 'MPI'], ['food', 'Food'], ['production', 'Production'], ['gold', 'Gold'],
  ['science', 'Science'], ['culture', 'Culture'], ['faith_yield', 'Faith'],
  ['happiness', 'Happiness'], ['n_cities', 'Cities'],
]
const C_COLS = [
  ['rank', '#'], ['name', 'City'], ['state', 'State'], ['district', 'District'],
  ['pop', 'Population'], ['tags', 'Specialisation'], ['y_gold', 'Gold'], ['y_prod', 'Production'],
  ['y_sci', 'Science'], ['y_culture', 'Culture'], ['y_faith', 'Faith'], ['happiness', 'Happiness'],
]
const S_COLS = [
  ['state', 'State'], ['pop', 'Population'], ['gsdp_pc', 'GSDP/person'], ['mpi', 'MPI'],
  ['literacy', 'Literacy'], ['urban_share', 'Urban'], ['food', 'Food'],
  ['production', 'Production'], ['gold', 'Gold'], ['science', 'Science'],
  ['culture', 'Culture'], ['faith_yield', 'Faith'], ['happiness', 'Happiness'],
]

function valueText(key, v) {
  if (v == null || v === '') return '—'
  if (Array.isArray(v)) return v.join(' · ')
  if (key === 'pop') return compactPeople(v)
  if (key === 'gsdp_pc') return `₹${fmt(v, 0)}`
  if (key === 'density') return `${fmt(v, 0)}/km²`
  if (key === 'mpi') return `${fmt(v, 1)}%`
  if (['literacy', 'urban_share', 'happiness'].includes(key)) return `${fmt(v, 1)}%`
  if (typeof v === 'number') return fmt(v, 2)
  return String(v)
}

function csvEscape(v) {
  const s = Array.isArray(v) ? v.join('; ') : v == null ? '' : String(v)
  return `"${s.replace(/"/g, '""')}"`
}

export default function Explorer({ data, meta, onClose, onSelectHex, onSelectCity, focusDistrict }) {
  const [tab, setTab] = useState('districts')
  const [query, setQuery] = useState('')
  const [stateFilter, setStateFilter] = useState('')
  const [sort, setSort] = useState({ key: 'pop', dir: -1 })
  const [xMetric, setXMetric] = useState('literacy')
  const [yMetric, setYMetric] = useState('gsdp_pc')
  const [active, setActive] = useState(null)

  useEffect(() => {
    if (focusDistrict == null) return
    const d = data.districts.find((x) => x.idx === focusDistrict)
    if (d) {
      setTab('districts')
      setQuery(d.name)
      setActive(d.idx)
    }
  }, [focusDistrict, data])

  const rows = tab === 'districts' ? data.districts : tab === 'cities' ? data.cities : data.states
  const cols = tab === 'districts' ? D_COLS : tab === 'cities' ? C_COLS : S_COLS
  const states = useMemo(() => {
    const key = tab === 'states' ? 'state' : 'state'
    return [...new Set(rows.map((r) => r[key]).filter(Boolean))].sort()
  }, [rows, tab])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    let out = rows
    if (stateFilter) out = out.filter((r) => (r.state || '').toLowerCase() === stateFilter.toLowerCase())
    if (q) {
      out = out.filter((r) =>
        [r.name, r.state, r.district, r.tags?.join(' '), r.state].filter(Boolean)
          .join(' ').toLowerCase().includes(q))
    }
    const { key, dir } = sort
    out = [...out].sort((a, b) => {
      const av = a[key], bv = b[key]
      if (av == null && bv == null) return 0
      if (av == null) return 1
      if (bv == null) return -1
      if (typeof av === 'string') return av.localeCompare(bv) * dir
      return (av - bv) * dir
    })
    return out
  }, [rows, query, stateFilter, sort])

  const metrics = tab === 'states' ? STATE_METRICS : EXPLORER_METRICS.filter(([k]) =>
    filtered.some((r) => typeof r[k] === 'number'))

  function focusRow(r) {
    if (tab === 'cities') {
      if (onSelectCity) onSelectCity(r.hex, r.name, { lon: r.lon, lat: r.lat, zoom: 8 })
      else onSelectHex(r.hex, { lon: r.lon, lat: r.lat, zoom: 8 })
      onClose()
      return
    }
    if (tab === 'states') {
      const ds = data.districts.filter((d) => d.state === r.state && d.lon && d.lat)
      if (!ds.length) return
      const lon = ds.reduce((s, d) => s + d.lon, 0) / ds.length
      const lat = ds.reduce((s, d) => s + d.lat, 0) / ds.length
      onSelectHex(ds[0].hex, { lon, lat, zoom: 6.2, state: r.state })
      onClose()
      return
    }
    setActive(r.idx)
    onSelectHex(r.hex, { lon: r.lon, lat: r.lat, zoom: 7.2, district: r.name })
    onClose()
  }

  function downloadCsv() {
    const keys = cols.map(([k]) => k)
    const lines = [keys.join(',')].concat(filtered.map((r) => keys.map((k) => csvEscape(r[k])).join(',')))
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `indiaciv-${tab}.csv`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  const scatter = useMemo(() => {
    const pts = filtered
      .map((r) => ({ r, x: Number(r[xMetric]), y: Number(r[yMetric]) }))
      .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y))
    if (!pts.length) return null
    const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y)
    let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys)
    if (x0 === x1) { x0 -= 1; x1 += 1 }
    if (y0 === y1) { y0 -= 1; y1 += 1 }
    const padX = (x1 - x0) * 0.06, padY = (y1 - y0) * 0.08
    x0 -= padX; x1 += padX; y0 -= padY; y1 += padY
    const W = 1180, H = 280, L = 64, R = 20, T = 12, B = 40
    const sx = (v) => L + ((v - x0) / (x1 - x0)) * (W - L - R)
    const sy = (v) => H - B - ((v - y0) / (y1 - y0)) * (H - T - B)
    return { pts, W, H, L, R, T, B, x0, x1, y0, y1, sx, sy }
  }, [filtered, xMetric, yMetric])

  const xLabel = [...EXPLORER_METRICS, ...STATE_METRICS].find(([k]) => k === xMetric)?.[1] || xMetric
  const yLabel = [...EXPLORER_METRICS, ...STATE_METRICS].find(([k]) => k === yMetric)?.[1] || yMetric

  return (
    <div className="modal-back explorer">
      <div className="modal-head">
        <div>
          <div className="kicker">Explorer</div>
          <h2>Districts, cities and states</h2>
          <p className="muted">Sort, search and plot the same values the map colours. Click a row or point to fly there.</p>
        </div>
        <button className="icon-btn big" onClick={onClose}>✕</button>
      </div>

      <div className="explorer-tabs">
        {[['districts', `Districts (${data.districts.length})`],
          ['cities', `Cities (${data.cities.length})`],
          ['states', `States (${data.states.length})`]].map(([k, l]) => (
          <button key={k} className={tab === k ? 'on' : ''} onClick={() => {
            setTab(k); setQuery(''); setActive(null)
            setSort({ key: k === 'cities' ? 'pop' : 'pop', dir: -1 })
            if (k === 'states') { setXMetric('literacy'); setYMetric('gsdp_pc') }
          }}>{l}</button>
        ))}
        <div className="spacer" />
        <button className="ghost" onClick={downloadCsv}>Download CSV</button>
      </div>

      <div className="explorer-controls">
        <input className="search wide" value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder={tab === 'cities' ? 'Search city, state, specialisation…' : 'Search name or state…'} />
        <select value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
          <option value="">All states</option>
          {states.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <span className="count">{filtered.length.toLocaleString('en-IN')} rows</span>
      </div>

      {scatter && (
        <div className="scatter-wrap">
          <div className="scatter-title">
            <span>{yLabel} <i>vs</i> {xLabel}</span>
            <span className="muted">click a dot to fly to its hex</span>
          </div>
          <svg viewBox={`0 0 ${scatter.W} ${scatter.H}`} className="scatter">
            {[0, 0.25, 0.5, 0.75, 1].map((t) => {
              const y = scatter.T + t * (scatter.H - scatter.T - scatter.B)
              const x = scatter.L + t * (scatter.W - scatter.L - scatter.R)
              return <g key={t}>
                <line x1={scatter.L} x2={scatter.W - scatter.R} y1={y} y2={y} className="grid" />
                <line y1={scatter.T} y2={scatter.H - scatter.B} x1={x} x2={x} className="grid" />
              </g>
            })}
            {scatter.pts.map((p, i) => (
              <circle key={i}
                cx={scatter.sx(p.x)} cy={scatter.sy(p.y)}
                r={active != null && (p.r.idx === active || p.r.name === active) ? 5 : 2.6}
                className={active != null && (p.r.idx === active || p.r.name === active) ? 'dot active' : 'dot'}
                onClick={() => focusRow(p.r)}>
                <title>{p.r.name || p.r.state}: {valueText(xMetric, p.x)} / {valueText(yMetric, p.y)}</title>
              </circle>
            ))}
            <text x={scatter.L} y={scatter.H - 10} className="axis-label">{xLabel}</text>
            <text x={10} y={scatter.H / 2} transform={`rotate(-90 10 ${scatter.H / 2})`} className="axis-label">{yLabel}</text>
          </svg>
          <div className="scatter-pickers">
            <label>X <select value={xMetric} onChange={(e) => setXMetric(e.target.value)}>
              {metrics.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </select></label>
            <label>Y <select value={yMetric} onChange={(e) => setYMetric(e.target.value)}>
              {metrics.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </select></label>
          </div>
        </div>
      )}

      <div className="table-wrap">
        <table>
          <thead><tr>{cols.map(([k, l]) => (
            <th key={k} onClick={() => setSort((s) => ({ key: k, dir: s.key === k ? -s.dir : -1 }))}>
              {l}{sort.key === k ? (sort.dir === -1 ? ' ↓' : ' ↑') : ''}
            </th>
          ))}</tr></thead>
          <tbody>
            {filtered.slice(0, 1000).map((r, i) => (
              <tr key={i} className={active === r.idx || active === r.name ? 'active' : ''}
                onClick={() => focusRow(r)}>
                {cols.map(([k]) => <td key={k}>{valueText(k, r[k])}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length > 1000 && <div className="table-note">Showing first 1,000 of {filtered.length}. Refine the search to see more.</div>}
      </div>
    </div>
  )
}
