import { useState } from 'react'
import { chooseEmailTime } from '../api.js'
import { formatMoment } from '../dates.js'

// When the emails of a date go out by themselves. All times are at the university.
export default function EmailTime({ dayId, status, onSaved }) {
  const { send_at, usual_time, has_timer_run } = status
  // Browsers want "2027-01-05T08:00" here, without seconds.
  const [value, setValue] = useState(send_at.slice(0, 16))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function save(sendAt) {
    setBusy(true)
    setError('')
    try {
      await chooseEmailTime(dayId, sendAt)
      setValue((sendAt ?? usual_time).slice(0, 16))
      await onSaved()
    } catch (problem) {
      setError(problem.message)
    }
    setBusy(false)
  }

  function handleSubmit(event) {
    event.preventDefault()
    save(value)
  }

  return (
    <section>
      <h2>Send automatically</h2>
      <p>
        {has_timer_run
          ? `The timer already ran, on ${formatMoment(send_at)}. Use the button for later changes.`
          : `Everyone who still needs an email gets it on ${formatMoment(send_at)}, Nepal time.`}
      </p>
      <details className="add">
        <summary>Change the time</summary>
        <form className="item-form" onSubmit={handleSubmit}>
          <label>
            Date and time
            <input
              type="datetime-local"
              value={value}
              required
              onChange={(event) => setValue(event.target.value)}
            />
          </label>
          <button type="submit" className="primary" disabled={busy}>
            Save
          </button>
          {send_at !== usual_time && (
            <button type="button" disabled={busy} onClick={() => save(null)}>
              Use the usual time
            </button>
          )}
        </form>
        <p className="hint">
          The usual time is 8 AM on the exam day, or 2 hours before the exam if that is
          earlier.
        </p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </details>
    </section>
  )
}
