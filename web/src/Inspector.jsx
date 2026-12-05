import { fmt, fmtUnit, compactPeople, colorFor, HEX_GROUPS, SOURCE_SHORT } from './lib.js'

function SourcePill({ id, meta, onOpenSource, compact = false }) {
  const s = meta.sources.find((x) => x.id === id)
  if (!s) return null
  return (
    <button className={`source-pill ${compact ? 'compact' : ''}`}
      title={`${s.name} — ${s.vintage}`}
      onClick={() => onOpenSource(id)}>
      {compact ? (SOURCE_SHORT[id] || 'src') : s.publisher.split(',')[0]}
    </button>
  )
}

function YieldBar({ y, value }) {
  const max = y.unit === '/100' ? 100 : 10
  const pct = value == null ? 0 : Math.max(0, Math.min(100, (value / max) * 100))
  return (
    <div className="yield">
      <div className="yield-head"><span>{y.label}</span><b>{value == null ? '—' : fmt(value, 1)}</b></div>
      <div className="yield-track"><i style={{ width: `${pct}%`, background: y.color }} /></div>
    </div>
  )
}

export default function Inspector({ hex, meta, lens, onOpenSource, onOpenHelp, onSelectDistrict }) {
  if (!hex) {
    return (
      <div className="inspector empty">
        <div className="kicker">Inspector</div>
        <h2>Click any hex</h2>
        <p className="muted">
          Every hex carries a Census-2011 district, a state, 19 lenses and seven Civ yields.
          Click the map, a city, or a row in the explorer to inspect it.
        </p>
        <div className="empty-stats">
          <div><b>{meta.totals.hexes.toLocaleString('en-IN')}</b><span>hexes</span></div>
          <div><b>{meta.totals.districts}</b><span>districts</span></div>
          <div><b>{meta.totals.cities.toLocaleString('en-IN')}</b><span>cities</span></div>
          <div><b>{meta.sources.length}</b><span>registered</span></div>
        </div>
        <div className="empty-note">
          <span className="dot amber" /> Grey hexes mean the source is genuinely missing,
          not zero. Open <button className="link" onClick={onOpenHelp}>Help &amp; gaps</button> for the register.
        </div>
      </div>
    )
  }

  const lensMeta = meta.lenses.find((l) => l.id === lens)
  const lensValue = hex[lensMeta.field]
  const lensColor = colorFor(lensValue, lensMeta, meta.coverage[lens])

  const sites = [
    ['UNESCO', hex.n_unesco], ['Parks', hex.n_park], ['Tiger reserves', hex.n_tiger],
    ['Ramsar', hex.n_ramsar], ['Universities', hex.n_uni], ['Rail stations', hex.n_rail],
    ['Airports', hex.n_air], ['Ports', hex.n_port], ['Defence', hex.n_def], ['Worship', hex.n_rel],
  ].filter(([, v]) => v > 0)

  return (
    <div className="inspector">
      <div className="inspector-top">
        <div>
          <div className="kicker">{hex.id} · {hex.state}</div>
          <h2>{hex.district || 'Unassigned'}</h2>
          <div className="sub">Primary Census 2011 district{hex.n_overlap > 1 ? ` · ${hex.n_overlap} districts overlap this hex` : ''} · {hex.lon.toFixed(2)}°E {hex.lat.toFixed(2)}°N</div>
        </div>
        <button className="icon-btn" title="Open district in explorer"
          onClick={() => onSelectDistrict(hex.di, hex)}>↗</button>
      </div>

      <div className="hero-row">
        <div>
          <div className="hero-num">{compactPeople(hex.pop)}</div>
          <div className="hero-label">people in this hex</div>
        </div>
        <div className="hero-side">
          <b>{fmt(hex.pop_density, 0)}</b>
          <span>people / km²</span>
        </div>
      </div>

      <div className="lens-focus" style={{ borderColor: lensColor + '88' }}>
        <div className="lens-focus-top">
          <span>{lensMeta.label}</span>
          <SourcePill id={lensMeta.source_id} meta={meta} onOpenSource={onOpenSource} compact />
        </div>
        <div className="lens-focus-value" style={{ color: lensColor }}>
          {lensValue == null ? 'No data' : fmtUnit(lensValue, lensMeta.unit, 1)}
        </div>
        <div className="lens-focus-method">{lensMeta.method}</div>
      </div>

      <div className="section-title">Civ yields <span>per turn</span></div>
      <div className="yield-grid">
        {meta.yields.map((y) => <YieldBar key={y.id} y={y} value={hex[y.id]} />)}
      </div>

      {sites.length > 0 && (
        <>
          <div className="section-title">Sites in this hex</div>
          <div className="chips">
            {sites.map(([k, v]) => <span className="chip" key={k}>{k} <b>{v}</b></span>)}
          </div>
        </>
      )}

      {HEX_GROUPS.map((g) => (
        <div className="group" key={g.label}>
          <div className="group-head">
            <span>{g.label}</span>
            <span className="pill-row">
              {g.sources.map((id) => (
                <SourcePill key={id} id={id} meta={meta} onOpenSource={onOpenSource} compact />
              ))}
            </span>
          </div>
          {g.fields.map(([key, label, unit]) => {
            const v = hex[key]
            return (
              <div className="row" key={key}>
                <span>{label}</span>
                <b className={v == null ? 'missing' : ''}>{fmtUnit(v, unit || '', 1)}</b>
              </div>
            )
          })}
        </div>
      ))}

      <div className="hex-foot">
        <div>
          <b>{hex.land_km2} km²</b> land · land fraction {Math.round((hex.land_frac || 0) * 100)}%
        </div>
        <button className="link" onClick={onOpenHelp}>Read the method &amp; gaps →</button>
      </div>
    </div>
  )
}
