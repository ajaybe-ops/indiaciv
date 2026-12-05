import { useEffect, useState } from 'react'
import { fmt } from './lib.js'

const TABS = [
  ['read', 'How to read'],
  ['sources', 'Sources'],
  ['gaps', 'Gaps'],
  ['method', 'Method'],
  ['boundary', 'Boundaries'],
]

const STATUS = {
  primary: 'Primary', proxy: 'Proxy', curated: 'Curated', partial: 'Partial',
  gap: 'Not obtained', documented: 'Documented',
}

export default function Help({ meta, initialTab = 'read', focusSource, onClose }) {
  const [tab, setTab] = useState(initialTab)
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')

  useEffect(() => { setTab(initialTab) }, [initialTab])
  useEffect(() => {
    if (focusSource) {
      setTab('sources')
      const s = meta.sources.find((x) => x.id === focusSource)
      setQ(s ? s.name : focusSource)
    }
  }, [focusSource, meta])

  const sources = meta.sources.filter((s) => {
    if (status && s.status !== status) return false
    if (!q.trim()) return true
    return [s.name, s.publisher, s.use, s.vintage, s.id].join(' ').toLowerCase()
      .includes(q.trim().toLowerCase())
  })

  return (
    <div className="modal-back help">
      <div className="modal-head">
        <div>
          <div className="kicker">Help &amp; methodology</div>
          <h2>What this atlas is — and what it is not</h2>
          <p className="muted">IndiaCiv is a coarse, source-cited translation of public Indian data into a Civ-like atlas. It is not a forecast, an official statistic, or a substitute for the original tables.</p>
        </div>
        <button className="icon-btn big" onClick={onClose}>✕</button>
      </div>

      <div className="help-tabs">
        {TABS.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}
      </div>

      {tab === 'read' && (
        <div className="help-body read-grid">
          <section>
            <h3>One hex ≈ 1,624 km²</h3>
            <p>The grid is a custom pointy-top hex grid with a 25 km circumradius in a sinusoidal equal-area projection. It has <b>{meta.totals.hexes.toLocaleString('en-IN')}</b> land-intersecting cells. H3 was unavailable on the build machine, so this is the documented custom-hex alternative.</p>
            <h3>Colour is one lens at a time</h3>
            <p>Pick a lens on the left. The legend shows the 2nd–98th percentile range. Values outside are clamped to the end colours; grey means <i>no source value</i>, not zero.</p>
            <h3>Yields are translations, not data</h3>
            <p>Food, Production, Gold, Science, Culture and Faith are composite Civ-style yields with published formulas. They are useful for comparison; they are not official estimates. Happiness is a separate 0–100 composite.</p>
          </section>
          <section>
            <h3>Population is Census 2011</h3>
            <p>District totals are Census 2011. They are distributed inside each district using WorldPop 2020 1-km weights and then rescaled so every district total is preserved. The total is <b>{fmt(meta.totals.population / 1e9, 3)} billion</b>, matching the 2011 Census.</p>
            <h3>State values stay state values</h3>
            <p>GSDP, MPI, NFHS-5, PLFS, ASI and similar tables are state-level. They are shown as state blocks, not invented district estimates. GSDP is allocated inside a state with a documented urbanisation tilt.</p>
            <h3>Boundary year</h3>
            <p>Districts and states are Census 2011. Telangana, Ladakh and the merged Dadra &amp; Nagar Haveli / Daman &amp; Diu are mapped to modern macro values and flagged. Read the <button className="link" onClick={() => setTab('boundary')}>boundary note</button>.</p>
          </section>
          <section className="wide">
            <h3>What is deliberately grey</h3>
            <p>VIIRS night lights were unavailable and are not faked. ASI monuments are not a point layer here. District-level NFHS and MPI are not used. GSDP is missing for four small units. The <button className="link" onClick={() => setTab('gaps')}>gaps register</button> lists every one with its impact.</p>
          </section>
        </div>
      )}

      {tab === 'sources' && (
        <div className="help-body">
          <div className="source-filters">
            <input className="search wide" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search source, publisher or use…" />
            <select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All statuses</option>
              {Object.entries(STATUS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </select>
            <span className="count">{sources.length} sources</span>
          </div>
          <div className="source-list">
            {sources.map((s) => (
              <div className="source-card" key={s.id}>
                <div className="source-top">
                  <span className={`status ${s.status}`}>{STATUS[s.status] || s.status}</span>
                  <span className="source-id">{s.id}</span>
                </div>
                <h4>{s.name}</h4>
                <div className="source-meta">{s.publisher} · {s.vintage} · {s.level}</div>
                <p>{s.use}</p>
                <a href={s.url} target="_blank" rel="noreferrer">Open source ↗</a>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'gaps' && (
        <div className="help-body">
          <div className="gap-intro">
            <b>{meta.gaps.length} registered gaps.</b> Every map that has a gap says so; every gap below says what it affects and why it is not silently filled.
          </div>
          <div className="gap-list">
            {meta.gaps.map((g) => (
              <div className={`gap-card ${g.status}`} key={g.id}>
                <div className="gap-top"><span className={`status ${g.status}`}>{STATUS[g.status] || g.status}</span><span className="source-id">{g.id}</span></div>
                <h4>{g.title}</h4>
                <p>{g.detail}</p>
              </div>
            ))}
          </div>
          <h3>Lens coverage</h3>
          <div className="coverage-table">
            <table>
              <thead><tr><th>Lens</th><th>Hexes with data</th><th>Missing</th><th>Median</th><th>P98</th></tr></thead>
              <tbody>
                {meta.lenses.map((l) => {
                  const c = meta.coverage[l.id] || {}
                  return <tr key={l.id}>
                    <td>{l.label}</td><td>{fmt(c.n, 0)}</td>
                    <td className={c.missing ? 'warn' : ''}>{fmt(c.missing, 0)}</td>
                    <td>{fmt(c.p50, 2)}</td><td>{fmt(c.p98, 2)}</td>
                  </tr>
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'method' && (
        <div className="help-body prose">
          <h3>Population allocation</h3>
          <p>Each Census-2011 district total is split across the hexes it intersects. The split weight is <code>max(WorldPop 2020 population, 1) × district area share</code>. Weights are rescaled so the district total is exactly preserved. Integer people are assigned by largest-remainder rounding inside each district; the national total is checked against 1,210,854,977.</p>
          <h3>Primary district, shared hexes</h3>
          <p>A 25 km hex can cross district and state lines. The inspector names the <i>primary</i> district (largest area overlap, with a small-state coverage adjustment) and says how many districts overlap. Census rates and population are population-weighted across every overlap; the label is not a claim that the whole hex is one district.</p>
          <h3>Per-capita and count variables</h3>
          <p>Literacy, religion, workers, household amenities and education are population-weighted across the districts overlapping a hex. Count variables (workers, households) are allocated with the same population share. Zero-population hexes inherit the primary district's rates and are marked in the coverage register.</p>
          <h3>State macro allocation</h3>
          <p>GSDP is divided by state population (Census 2011 denominator) to get a per-person value. Inside a state, each hex gets <code>pop × (0.70 + 0.60 × urban_share / 35)</code>, clipped to 0.65–1.35 and rescaled so the state GSDP total is preserved. This is an explicit urbanisation tilt, not a district GDP estimate.</p>
          <h3>Yields</h3>
          <ul>
            <li><b>Food</b> = 10 × (0.55 cropland + 0.20 rainfall suitability + 0.15 (1 − water stress) + 0.10 temperature suitability) × land fraction.</li>
            <li><b>Production</b> = 10 × (0.45 industrial index + 0.35 local power/1,000 MW + 0.20 mining share/0.20).</li>
            <li><b>Gold</b> = 10 × log(1 + allocated GSDP in ₹bn) / log(501).</li>
            <li><b>Science</b> = state AISHE GER + local universities + NIRF top-25 score, 0–100.</li>
            <li><b>Culture</b> = UNESCO × 3 + worship sites + parks, plus visitor intensity.</li>
            <li><b>Faith</b> = religious diversity (Simpson) + major worship sites.</li>
            <li><b>Happiness</b> = weighted available components: health, electricity, 100−MPI, 100−water stress, 100−disaster risk, sanitation, literacy.</li>
          </ul>
          <h3>Grey is not zero</h3>
          <p>Nulls are preserved end-to-end. A null lens value is drawn grey and the inspector says “No data”. The coverage register counts every null. This is why some state-level lenses show whole-state blocks: the source simply does not support a finer claim.</p>
          <h3>Reproducibility</h3>
          <p>The pipeline is in the public repository. It runs from raw public downloads through <code>pipeline/build_dataset.py</code> to the JSON in <code>public/data</code>. Source links, vintages and status flags are in the Sources tab and in <code>DATA_NOTES.md</code>.</p>
        </div>
      )}

      {tab === 'boundary' && (
        <div className="help-body prose">
          <h3>Why 2011?</h3>
          <p>The only complete, openly joinable district table with population, literacy, religion, workers and household amenities is Census 2011. Using it keeps every district total auditable. The cost is that the map's districts are 2011 districts, not today's 700+ districts.</p>
          <h3>What changed</h3>
          <ul>
            <li><b>Telangana</b> was carved out of Andhra Pradesh in 2014. The 2011 Andhra Pradesh districts of Adilabad, Hyderabad, Karimnagar, Khammam, Mahbubnagar, Medak, Nalgonda, Nizamabad, Rangareddy and Warangal are labelled Telangana for modern state values.</li>
            <li><b>Ladakh</b> became a separate UT in 2019. Leh and Kargil are labelled Ladakh. 2011 J&amp;K macro values are used only where a modern Ladakh value is unavailable, and that is flagged.</li>
            <li><b>Dadra &amp; Nagar Haveli</b> and <b>Daman &amp; Diu</b> merged in 2020. The 2011 units remain separate; the combined modern MPI value is applied to both and flagged.</li>
            <li>New districts created after 2011 are not separately represented. They remain inside their 2011 parent district.</li>
          </ul>
          <h3>The 'Data Not Available' feature</h3>
          <p>The 2011 shapefile contains one feature called <i>Data Not Available</i> in Jammu &amp; Kashmir with Census code 0 and zero population. It covers 59–70 hexes depending on overlap and is deliberately grey for Census-derived lenses. It is not assigned invented people.</p>
          <h3>Map disclaimer</h3>
          <p>Boundaries are those of the DataMeet Census-2011 district shapefile. They are used for data joining and display only. The atlas does not take a position on disputed boundaries.</p>
        </div>
      )}

      <div className="help-foot">
        Generated {meta.generated} · {meta.sources.length} registered sources · {meta.totals.hexes.toLocaleString('en-IN')} hexes · built from public data
      </div>
    </div>
  )
}
