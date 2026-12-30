import { useState } from 'react'

// A button that asks once more before it does something important.
export default function ConfirmButton({ label, question, kind = 'primary', onConfirm }) {
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleConfirm() {
    setBusy(true)
    setError('')
    try {
      await onConfirm()
    } catch (problem) {
      setError(problem.message)
    }
    setBusy(false)
    setAsking(false)
  }

  return (
    <div>
      {asking ? (
        <div className="notice">
          <p>{question}</p>
          <div className="actions">
            <button className={kind} disabled={busy} onClick={handleConfirm}>
              {label}
            </button>
            <button disabled={busy} onClick={() => setAsking(false)}>
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <button
          className={kind === 'primary' ? 'primary' : undefined}
          onClick={() => setAsking(true)}
        >
          {label}
        </button>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
