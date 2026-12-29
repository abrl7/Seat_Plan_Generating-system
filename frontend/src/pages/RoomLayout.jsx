import { useEffect, useState } from 'react'
import { getLayout } from '../api.js'
import LayoutEditor from '../components/LayoutEditor.jsx'

// Loads a room's layout, then hands it to the editor.
export default function RoomLayout({ item: room }) {
  const [layout, setLayout] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let ignore = false
    getLayout(room.id).then(
      (result) => !ignore && setLayout(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [room.id])

  if (error) {
    return (
      <p className="error" role="alert">
        {error}
      </p>
    )
  }
  if (!layout) return <p>Loading…</p>
  return <LayoutEditor room={room} initialLayout={layout} />
}
