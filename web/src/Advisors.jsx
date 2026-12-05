import { useEffect, useState } from 'react'
import { fmtUnit, colorFor } from './lib.js'

const GLYPH = {
  'The Steward': '◈', 'The Agronomist': '❦', 'The Engineer': '⚒', 'The Scholar': '✦',
  'The Curator': '❧', 'The Healer': '✚', 'The Ecologist': '❉', 'The Marshal': '⛨',
  'The Minister of Faith': '☸',
}

export default function Advisors({ meta, hex, lens, onClose, onOpenHelp }) {
  const focused = meta.advisors.find((a) => a.focus === lens) || meta.advisors[0]
  const [active, setActive] = useState(focused.name)

  useEffect(() => { setActive(focused.name) }, [focused.name])

  const advisor = meta.advisors.find((a) => a.name === active) || focused
  const l = meta.lenses.find((x) => x.id === advisor.focus)
  const val = hex && l ? hex[l.field] : null
  const col = l ? colorFor(val, l, meta.coverage[l.id]) : '#ffd166'

  return (
    <div className="modal-back advisors">
      <div className="modal-head">
        <div>
          <div className="kicker">The court</div>
          <h2>Nine advisors, nine ways to read a hex</h2>
          <p className="muted">Each advisor reads one lens and one part of the Civ translation. Pick a card; the advice changes with the selected hex.</p>
        </div>
        <button className="icon-btn big" onClick={onClose}>✕</button>
      </div>

      <div className="advisor-grid">
        {meta.advisors.map((a) => (
          <button key={a.name} className={`advisor-card ${active === a.name ? 'on' : ''}`}
            style={{ '--accent': a.color }} onClick={() => setActive(a.name)}>
            <span className="advisor-glyph" style={{ color: a.color }}>{GLYPH[a.name] || '◆'}</span>
            <span className="advisor-name">{a.name}</span>
            <span className="advisor-role">{a.role}</span>
          </button>
        ))}
      </div>

      <div className="advisor-detail" style={{ '--accent': advisor.color }}>
        <div className="advisor-detail-head">
          <span className="advisor-glyph big" style={{ color: advisor.color }}>{GLYPH[advisor.name] || '◆'}</span>
          <div>
            <div className="kicker">{advisor.role}</div>
            <h3>{advisor.name}</h3>
            <p>{advisor.blurb}</p>
          </div>
          {hex && l && (
            <div className="advisor-value">
              <span>{l.label}</span>
              <b style={{ color: col }}>{val == null ? 'No data' : fmtUnit(val, l.unit, 1)}</b>
              <small>{hex.district}, {hex.state}</small>
            </div>
          )}
        </div>
        <div className="advisor-advice">
          {advisor.advice.map((line, i) => <div className="advice-line" key={i}><i>{i + 1}</i><span>{line}</span></div>)}
        </div>
        {!hex && <div className="advisor-note">Select a hex to see the advisor read its {l?.label || 'focus'} value. <button className="link" onClick={onClose}>Back to map</button></div>}
        <div className="advisor-foot">
          <span>Reading <b>{l?.label}</b> · source <b>{l?.source_id}</b></span>
          <button className="link" onClick={() => onOpenHelp(l?.source_id)}>Open source register →</button>
        </div>
      </div>
    </div>
  )
}
