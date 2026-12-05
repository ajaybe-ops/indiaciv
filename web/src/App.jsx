import { useCallback, useEffect, useMemo, useState } from 'react'
import MapView from './MapView.jsx'
import Inspector from './Inspector.jsx'
import CityView from './CityView.jsx'
import Explorer from './Explorer.jsx'
import Help from './Help.jsx'
import Advisors from './Advisors.jsx'
import Tour from './Tour.jsx'
import { LENS_GROUPS, colorFor, scaleFor, compactPeople, fmtUnit } from './lib.js'

const BASE = import.meta.env.BASE_URL.endsWith('/') ? import.meta.env.BASE_URL : import.meta.env.BASE_URL + '/'
const FILES = { meta: 'meta.json', hexes: 'hexes.geojson', districts: 'districts.json', states: 'states.json', cities: 'cities.json', points: 'points.json', wonders: 'wonders.json' }

async function loadAll() {
  const entries = await Promise.all(Object.entries(FILES).map(async ([k, f]) => {
    const r = await fetch(`${BASE}data/${f}`)
    if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`)
    return [k, await r.json()]
  }))
  return Object.fromEntries(entries)
}

const OVERLAY_DEFS = [
  ['cities', 'Cities'], ['heritage', 'Heritage & parks'],
  ['power', 'Power plants'], ['transport', 'Ports & airports'], ['defence', 'Defence'],
]

export default function App() {
  const q = useMemo(() => new URLSearchParams(window.location.search), [])
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [lens, setLens] = useState(q.get('lens') || 'population')
  const [selectedId, setSelectedId] = useState(q.get('hex') || null)
  const [selectedCityName, setSelectedCityName] = useState(q.get('city') || null)
  const [focus, setFocus] = useState(null)
  const [modal, setModal] = useState(q.get('panel') || null)
  const [helpTab, setHelpTab] = useState(q.get('helptab') || 'read')
  const [helpSource, setHelpSource] = useState(null)
  const [explorerDistrict, setExplorerDistrict] = useState(null)
  const [overlays, setOverlays] = useState({ cities: true, heritage: true, power: false, transport: true, defence: false })
  const [query, setQuery] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [toast, setToast] = useState('')
  const [tour, setTour] = useState(() => {
    if (!q.has('tour')) return null
    const n = parseInt(q.get('step') || q.get('tour') || '1', 10)
    return Number.isFinite(n) ? Math.max(0, n - 1) : 0
  })

  useEffect(() => {
    loadAll().then(setData).catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(''), 2600)
    return () => clearTimeout(t)
  }, [toast])

  const hexById = useMemo(() => {
    const m = new Map()
    data?.hexes?.features?.forEach((f) => m.set(f.properties.id, f.properties))
    return m
  }, [data])

  const cities = data?.cities || []
  const points = data?.points || []
  const districts = data?.districts || []
  const selectedHex = selectedId ? hexById.get(selectedId) : null
  const selectedCity = selectedCityName
    ? cities.find((c) => c.name === selectedCityName && (!selectedId || c.hex === selectedId)) ||
      cities.find((c) => c.name === selectedCityName)
    : null
  const selectedDistrict = selectedHex ? districts.find((d) => d.idx === selectedHex.di) : null
  const selectedCityDistrict = selectedCity
    ? districts.find((d) => d.name === selectedCity.district && d.state === selectedCity.state) ||
      districts.find((d) => d.name === selectedCity.district)
    : null
  const lensMeta = data?.meta?.lenses.find((l) => l.id === lens) || data?.meta?.lenses[0]
  const usedSources = data?.meta?.sources?.filter((s) => s.status !== 'gap').length || 0

  // keep URL state shareable
  useEffect(() => {
    const p = new URLSearchParams()
    if (lens && lens !== 'population') p.set('lens', lens)
    if (selectedId) p.set('hex', selectedId)
    if (selectedCityName) p.set('city', selectedCityName)
    if (modal) p.set('panel', modal)
    if (modal === 'help' && helpTab !== 'read') p.set('helptab', helpTab)
    if (tour != null) { p.set('tour', '1'); p.set('step', String(tour + 1)) }
    const qs = p.toString()
    window.history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : ''))
  }, [lens, selectedId, selectedCityName, modal, helpTab, tour])

  useEffect(() => {
    if (selectedId && data && !hexById.has(selectedId)) setSelectedId(null)
  }, [selectedId, data, hexById])

  const selectHex = useCallback((id, f = null) => {
    setSelectedId(id)
    setSelectedCityName(null)
    setModal(null)
    if (f && f.lon != null) setFocus({ ...f, ts: Date.now() })
  }, [])

  const selectCity = useCallback((hexId, name, f = null) => {
    setSelectedId(hexId)
    setSelectedCityName(name)
    setSidebarOpen(false)
    if (f && f.lon != null) setFocus({ ...f, ts: Date.now() })
  }, [])

  const openHelp = useCallback((tab = 'read') => {
    setHelpSource(null)
    setHelpTab(tab)
    setModal('help')
  }, [])

  const openSource = useCallback((id) => {
    setHelpSource(id)
    setHelpTab('sources')
    setModal('help')
  }, [])

  const openExplorerDistrict = useCallback((di) => {
    setExplorerDistrict(di)
    setModal('explorer')
  }, [])

  // search
  const searchResults = useMemo(() => {
    const s = query.trim().toLowerCase()
    if (s.length < 2) return []
    const cs = cities.filter((c) => c.name.toLowerCase().includes(s)).slice(0, 7)
    const ds = districts.filter((d) => d.name.toLowerCase().includes(s) || d.state.toLowerCase().includes(s)).slice(0, 6)
    return [...cs.map((c) => ({ type: 'city', c })), ...ds.map((d) => ({ type: 'district', d }))]
  }, [query, cities, districts])

  function goSearch(r) {
    setQuery(''); setSearchOpen(false)
    if (r.type === 'city') selectCity(r.c.hex, r.c.name, { lon: r.c.lon, lat: r.c.lat, zoom: 8 })
    else selectHex(r.d.hex, { lon: r.d.lon, lat: r.d.lat, zoom: 7.2 })
  }

  // tour steps
  const tourSteps = useMemo(() => {
    if (!data) return []
    const city = (name) => {
      const c = cities.find((x) => x.name === name)
      return c ? { hex: c.hex, focus: { lon: c.lon, lat: c.lat, zoom: 7.4 }, city: name } : {}
    }
    const maxPower = points.filter((p) => p.cat === 'power' && p.metric)
      .sort((a, b) => b.metric - a.metric)[0]
    const park = points.find((p) => p.cat === 'tiger' && /Kaziranga/i.test(p.name))
    const agra = city('Agra')
    const patna = city('Patna')
    return [
      { title: 'India in 2,197 hexes', lens: 'population', focus: { lon: 79.2, lat: 22.5, zoom: 3.6 }, hex: null,
        text: 'A 25 km hex grid over Census 2011 districts. Every colour is one public source. Click any hex to open its district, its 19 lenses and its Civ yields.' },
      { title: 'People', lens: 'population', ...city('Delhi'), text: 'Population is Census 2011, distributed inside districts with WorldPop 2020 weights. The national total is preserved exactly: 1.21 billion.' },
      { title: 'Literacy', lens: 'literacy', ...city('Thiruvananthapuram'), text: 'Kerala and the south light up on literacy. The pattern is a population-weighted district rate, not a city estimate.' },
      { title: 'Gold follows output', lens: 'economy', ...city('Mumbai'), text: 'GSDP is state-level. Inside a state it is allocated by population with an explicit urbanisation tilt; state totals are preserved.' },
      { title: 'Food is land and water', lens: 'agriculture', ...city('Ludhiana'), text: 'Cropland is observed from ESA WorldCover. Food yield combines it with rainfall, temperature and groundwater stress.' },
      { title: 'The grid is physical', lens: 'power', hex: maxPower?.hex, focus: maxPower ? { lon: maxPower.lon, lat: maxPower.lat, zoom: 7.3 } : null,
        text: 'Power is point capacity from WRI. A hex with no plant is a real zero; a hex with 9,000 MW is a real concentration.' },
      { title: 'Culture is not just a monument', lens: 'heritage', ...agra, text: 'UNESCO sites, major worship sites, parks and tiger reserves are counted in the hex. Agra carries a dense heritage score.' },
      { title: 'Biodiversity', lens: 'biodiversity', hex: park?.hex, focus: park ? { lon: park.lon, lat: park.lat, zoom: 7.2 } : null,
        text: 'Protected areas are presence points, not full park polygons. The score weights tiger reserves highest, then parks, biosphere and Ramsar sites.' },
      { title: 'Poverty is a state claim', lens: 'poverty', ...patna, text: 'NITI MPI 2023 is state-level. The atlas shows whole-state blocks rather than inventing district poverty values.' },
      { title: 'The explorer', lens: 'literacy', panel: 'explorer', hex: null, focus: { lon: 79.2, lat: 22.5, zoom: 3.6 },
        text: 'Sort 640 districts, 2,978 cities and 37 states. The scatter plot is linked to the map: click a dot and fly to its hex.' },
      { title: 'The court', lens: 'health', panel: 'advisors', hex: null, focus: { lon: 79.2, lat: 22.5, zoom: 3.6 },
        text: 'Nine advisors read one lens each. They are a reading aid, not authorities; their cards say which source and which gap they are working with.' },
      { title: 'Read the gaps', lens: 'population', panel: 'help', helpTab: 'gaps', hex: null, focus: { lon: 79.2, lat: 22.5, zoom: 3.6 },
        text: 'Every missing value has a register entry. Grey is not zero. The atlas is deliberately explicit about what it does not know.' },
    ]
  }, [data, cities, points])

  useEffect(() => {
    if (tour == null || !tourSteps.length) return
    const s = tourSteps[tour]
    if (!s) return
    if (s.lens) setLens(s.lens)
    if ('hex' in s) { setSelectedId(s.hex); setSelectedCityName(s.city || null) }
    if (s.focus) setFocus({ ...s.focus, ts: Date.now() })
    if (s.panel) {
      if (s.panel === 'help' && s.helpTab) setHelpTab(s.helpTab)
      setModal(s.panel)
    } else {
      setModal(null)
    }
  }, [tour, tourSteps])

  useEffect(() => {
    const h = (e) => {
      if (e.key === 'Escape') {
        if (modal) setModal(null)
        else if (tour != null) setTour(null)
        else if (selectedCityName) setSelectedCityName(null)
      }
      if (tour != null && e.key === 'ArrowRight') setTour((t) => (t == null ? t : Math.min(tourSteps.length - 1, t + 1)))
      if (tour != null && e.key === 'ArrowLeft') setTour((t) => (t == null ? t : Math.max(0, t - 1)))
    }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [modal, tour, selectedCityName, tourSteps.length])

  if (error) {
    return <div className="loading"><div className="load-card"><h1>IndiaCiv</h1><p>The data could not load: {error}</p><p className="muted">Run <code>npm run dev</code> from <code>web/</code>, or serve the built <code>dist/</code> folder.</p></div></div>
  }
  if (!data) {
    return <div className="loading"><div className="load-card"><div className="load-hex" /><h1>IndiaCiv</h1><p>Loading 40 public sources, 2,197 hexes and 640 districts…</p></div></div>
  }

  const cov = data.meta.coverage[lens] || {}
  const sc = scaleFor(lensMeta, cov)
  const legendPal = sc.pal.join(', ')

  return (
    <div className="app">
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="brand">
          <div className="logo">IC</div>
          <div>
            <h1>IndiaCiv</h1>
            <span>An atlas of India from public data</span>
          </div>
        </div>

        <div className="sidebar-actions">
          <button className="primary" onClick={() => { setExplorerDistrict(null); setModal('explorer') }}>Explorer</button>
          <button className="ghost" onClick={() => setModal('advisors')}>Advisors</button>
          <button className="ghost" onClick={() => openHelp('read')}>Help</button>
          <button className="ghost" onClick={() => { setTour(0); setSidebarOpen(false) }}>Tour</button>
        </div>

        <div className="search-wrap">
          <input
            className="search"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setSearchOpen(true) }}
            onFocus={() => setSearchOpen(true)}
            placeholder="Search a city or district…"
          />
          {searchOpen && searchResults.length > 0 && (
            <div className="search-results">
              {searchResults.map((r, i) => (
                <button key={i} onClick={() => goSearch(r)}>
                  <span className={`cat-dot ${r.type}`} />
                  <span>{r.type === 'city' ? r.c.name : r.d.name}</span>
                  <small>{r.type === 'city' ? `${r.c.state} · city` : `${r.d.state} · district`}</small>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="sidebar-scroll">
          <div className="side-label">Lenses <span>19</span></div>
          {LENS_GROUPS.map((g) => (
            <div className="lens-group" key={g.id}>
              <div className="group-label">{g.label}</div>
              {g.ids.map((id) => {
                const l = data.meta.lenses.find((x) => x.id === id)
                if (!l) return null
                const lcov = data.meta.coverage[id] || {}
                const c = colorFor(lcov.p50, l, lcov)
                return (
                  <button key={id} className={`lens-btn ${lens === id ? 'on' : ''}`}
                    onClick={() => setLens(id)} title={l.method}>
                    <span className="swatch" style={{ background: `linear-gradient(135deg, ${c}, ${colorFor(lcov.max, l, lcov)})` }} />
                    <span className="lens-name">{l.label}</span>
                    <span className="lens-unit">{l.unit.split(' ')[0]}</span>
                  </button>
                )
              })}
            </div>
          ))}

          <div className="side-label">Overlays</div>
          <div className="overlays">
            {OVERLAY_DEFS.map(([k, l]) => (
              <label key={k} className="toggle">
                <input type="checkbox" checked={overlays[k]} onChange={(e) => setOverlays((o) => ({ ...o, [k]: e.target.checked }))} />
                <span>{l}</span>
              </label>
            ))}
          </div>

          <div className="side-stats">
            <div><b>{data.meta.totals.hexes.toLocaleString('en-IN')}</b><span>hexes</span></div>
            <div><b>{data.meta.totals.districts}</b><span>districts</span></div>
            <div><b>{compactPeople(data.meta.totals.population)}</b><span>people</span></div>
            <div><b>{data.meta.sources.length}</b><span>registered sources</span></div>
          </div>
        </div>

        <div className="side-foot">
          <button className="share" onClick={() => {
            navigator.clipboard?.writeText(window.location.href).then(
              () => setToast('Link copied — it restores this lens and hex.'),
              () => setToast('Copy failed; the URL is in the address bar.'))
          }}>Share this view</button>
          <span className="tiny">{usedSources} used · {data.meta.sources.length} registered · Census 2011</span>
        </div>
      </aside>

      <main className="main">
        <button className="sidebar-toggle" onClick={() => setSidebarOpen((s) => !s)}>☰</button>
        <MapView
          hexes={data.hexes}
          cities={cities}
          points={points}
          meta={data.meta}
          lens={lens}
          selectedId={selectedId}
          onSelectHex={selectHex}
          onSelectCity={selectCity}
          overlays={overlays}
          focus={focus}
        />

        <div className="map-top">
          <div className="map-lens">
            <span className="kicker">Lens</span>
            <b>{lensMeta.label}</b>
            <span className="muted">{lensMeta.unit}</span>
          </div>
          <button className="ghost map-help" onClick={() => openHelp('read')}>Method &amp; sources</button>
        </div>

        <div className="legend">
          <div className="legend-top">
            <span>{lensMeta.label}</span>
            <button className="link" onClick={() => openSource(lensMeta.source_id)}>{lensMeta.source_id} ↗</button>
          </div>
          <div className="legend-bar" style={{ background: `linear-gradient(90deg, ${legendPal})` }} />
          <div className="legend-scale">
            <span>{fmtUnit(cov.p02, lensMeta.unit, 0)}</span>
            <span>{fmtUnit(cov.p50, lensMeta.unit, 0)}</span>
            <span>{fmtUnit(cov.p98, lensMeta.unit, 0)}</span>
          </div>
          <div className="legend-note">
            {lensMeta.reverse ? 'Higher is worse · ' : ''}P2–P98 colour range · grey = no data
          </div>
        </div>

        <div className="right-panel">
          {selectedCity ? (
            <CityView
              city={selectedCity}
              hex={selectedHex}
              district={selectedCityDistrict || selectedDistrict}
              points={points}
              meta={data.meta}
              onBack={() => setSelectedCityName(null)}
              onOpenHelp={openSource}
            />
          ) : (
            <Inspector
              hex={selectedHex}
              meta={data.meta}
              lens={lens}
              onOpenSource={openSource}
              onOpenHelp={() => openHelp('read')}
              onSelectDistrict={openExplorerDistrict}
            />
          )}
        </div>
      </main>

      {modal === 'explorer' && (
        <Explorer data={data} meta={data.meta} onClose={() => setModal(null)}
          onSelectHex={selectHex} onSelectCity={selectCity} focusDistrict={explorerDistrict} />
      )}
      {modal === 'help' && (
        <Help meta={data.meta} initialTab={helpTab} focusSource={helpSource}
          onClose={() => { setModal(null); setHelpSource(null) }} />
      )}
      {modal === 'advisors' && (
        <Advisors meta={data.meta} hex={selectedHex} lens={lens}
          onClose={() => setModal(null)} onOpenHelp={openSource} />
      )}

      {tour != null && (
        <Tour steps={tourSteps} step={tour}
          onNext={(delta = 1) => setTour((t) => {
            if (t == null) return t
            const n = t + delta
            if (n >= tourSteps.length) { setModal(null); return null }
            return Math.max(0, n)
          })}
          onPrev={() => setTour((t) => Math.max(0, (t ?? 0) - 1))}
          onClose={() => { setTour(null); setModal(null) }} />
      )}

      {toast && <div className="toast">{toast}</div>}
    </div>
  )
}
