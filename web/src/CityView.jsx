import { fmt, fmtUnit, compactPeople } from './lib.js'

export default function CityView({ city, hex, district, points, meta, onBack, onOpenHelp }) {
  if (!city) return null
  const nearby = points.filter((p) => p.hex === city.hex).slice(0, 14)
  return (
    <div className="inspector city-view">
      <button className="back-link" onClick={onBack}>← Back to hex</button>
      <div className="kicker">City · rank {city.rank} · {city.state}</div>
      <h2>{city.name}</h2>
      <div className="sub">{city.district} district · {hex?.id}</div>

      <div className="hero-row">
        <div>
          <div className="hero-num">{compactPeople(city.pop)}</div>
          <div className="hero-label">city population (GeoNames 2024)</div>
        </div>
        <div className="hero-side">
          <b>{hex ? fmt(hex.pop_density, 0) : '—'}</b>
          <span>people / km² in hex</span>
        </div>
      </div>

      {city.tags?.length > 0 && (
        <div className="chips tags">
          {city.tags.map((t) => <span className="chip accent" key={t}>{t}</span>)}
        </div>
      )}

      <div className="section-title">Civ yields <span>this hex</span></div>
      <div className="yield-grid">
        {meta.yields.map((y) => {
          const v = hex?.[y.id]
          const max = y.unit === '/100' ? 100 : 10
          return (
            <div className="yield" key={y.id}>
              <div className="yield-head"><span>{y.label}</span><b>{v == null ? '—' : fmt(v, 1)}</b></div>
              <div className="yield-track"><i style={{ width: `${v == null ? 0 : Math.min(100, v / max * 100)}%`, background: y.color }} /></div>
            </div>
          )
        })}
      </div>

      <div className="group">
        <div className="group-head"><span>Local context</span></div>
        {[
          ['Literacy', hex?.literacy, '%'],
          ['Urban households', hex?.urban_share, '%'],
          ['GSDP per person', hex?.gsdp_pc, '₹'],
          ['Multidimensional poverty', hex?.mpi, '%'],
          ['Installed power', hex?.power_mw, 'MW'],
          ['Happiness', hex?.happiness, '0–100'],
        ].map(([label, v, unit]) => (
          <div className="row" key={label}><span>{label}</span><b>{fmtUnit(v, unit, 1)}</b></div>
        ))}
      </div>

      {district && (
        <div className="group">
          <div className="group-head"><span>District context · {district.name} {district.state !== city.state ? `(${district.state})` : ''}</span></div>
          {[
            ['District population', district.pop, 'people'],
            ['Literacy', district.literacy, '%'],
            ['Urban share', district.urban_share, '%'],
            ['MPI', district.mpi, '%'],
            ['Food yield', district.food, '/10'],
            ['Production', district.production, '/10'],
          ].map(([label, v, unit]) => (
            <div className="row" key={label}><span>{label}</span><b>{fmtUnit(v, unit, 1)}</b></div>
          ))}
        </div>
      )}

      {nearby.length > 0 && (
        <>
          <div className="section-title">Nearby sites <span>same hex</span></div>
          <div className="nearby">
            {nearby.map((p, i) => (
              <div className="nearby-row" key={i}>
                <span className={`cat-dot ${p.cat}`} />
                <span>{p.name}</span>
                <small>{p.cat}</small>
              </div>
            ))}
          </div>
        </>
      )}

      <div className="hex-foot">
        <div>City population is a GeoNames 2024 estimate; district values are Census 2011. GSDP is MoSPI 2022-23, poverty is NITI 2023 and power is WRI 2021.</div>
        <button className="link" onClick={() => onOpenHelp('geonames')}>Sources →</button>
      </div>
    </div>
  )
}
