export default function Tour({ steps, step, onNext, onPrev, onClose }) {
  const s = steps[step]
  if (!s) return null
  return (
    <div className="tour-overlay">
      <div className="tour-card">
        <div className="tour-top">
          <span className="kicker">Tour · {step + 1} / {steps.length}</span>
          <button className="icon-btn" onClick={onClose} title="End tour">✕</button>
        </div>
        <h3>{s.title}</h3>
        <p>{s.text}</p>
        <div className="tour-foot">
          <div className="tour-dots">
            {steps.map((_, i) => <i key={i} className={i === step ? 'on' : ''} onClick={() => onNext(i - step)} />)}
          </div>
          <div className="tour-buttons">
            {step > 0 && <button className="ghost" onClick={onPrev}>Back</button>}
            <button className="primary" onClick={() => (step === steps.length - 1 ? onClose() : onNext())}>
              {step === steps.length - 1 ? 'Finish' : 'Next →'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
