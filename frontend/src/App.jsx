import { useEffect, useState } from 'react'
import { getHealth } from './api.js'

const LABELS = {
  checking: 'Checking…',
  ok: 'Connected',
  unavailable: 'Not connected',
  unknown: 'Unknown',
}

function StatusRow({ name, status }) {
  return (
    <li>
      <span>{name}</span>
      <strong className={`status status-${status}`}>{LABELS[status]}</strong>
    </li>
  )
}

export default function App() {
  const [health, setHealth] = useState({ api: 'checking', database: 'checking' })

  useEffect(() => {
    let ignore = false
    getHealth()
      .then((result) => {
        if (!ignore) setHealth(result)
      })
      .catch(() => {
        // Without the API we can't know how the database is doing.
        if (!ignore) setHealth({ api: 'unavailable', database: 'unknown' })
      })
    return () => {
      ignore = true
    }
  }, [])

  return (
    <main>
      <h1>Exam Seat Plan Generator</h1>
      <p>Setup check</p>
      <ul aria-live="polite">
        <StatusRow name="API" status={health.api} />
        <StatusRow name="Database" status={health.database} />
      </ul>
    </main>
  )
}
