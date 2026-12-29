import { useEffect, useState } from 'react'
import { getLayout, listItems } from '../api.js'
import {
  countGrid,
  fillGrid,
  gridFromBenches,
  MAX_COLUMNS,
  MAX_ROWS,
  MAX_SEATS,
} from '../layout.js'
import ItemForm from './ItemForm.jsx'

const SIZE_FIELDS = [
  { name: 'rows', label: 'Rows', type: 'number', min: 1, max: MAX_ROWS },
  { name: 'columns', label: 'Benches in a row', type: 'number', min: 1, max: MAX_COLUMNS },
  { name: 'seats', label: 'Seats on most benches', type: 'number', min: 1, max: MAX_SEATS },
]

// Shown for an empty room: fill a grid, or copy another room.
export default function LayoutStart({ roomId, onStart }) {
  const [rooms, setRooms] = useState([])
  const [copyError, setCopyError] = useState('')

  useEffect(() => {
    let ignore = false
    Promise.all([listItems('rooms'), listItems('buildings')]).then(
      ([allRooms, buildings]) => {
        if (ignore) return
        const codes = new Map(buildings.map(({ id, code }) => [id, code]))
        setRooms(
          allRooms
            .filter(({ id }) => id !== roomId)
            .map(({ id, name, building_id }) => ({
              value: id,
              label: `${codes.get(building_id)}, ${name}`,
            }))
            .sort((a, b) => a.label.localeCompare(b.label, undefined, { numeric: true })),
        )
      },
      (problem) => !ignore && setCopyError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [roomId])

  function handleSize({ rows, columns, seats }) {
    onStart(fillGrid(Number(rows), Number(columns), Number(seats)))
  }

  async function handleCopy({ source }) {
    const grid = gridFromBenches((await getLayout(source)).benches)
    if (countGrid(grid).benches === 0) throw new Error('That room has no benches yet.')
    onStart(grid)
  }

  return (
    <>
      <p className="hint">
        Start with the usual size. You can change single benches and add aisles next.
      </p>
      <ItemForm fields={SIZE_FIELDS} submitLabel="Create grid" onSubmit={handleSize} />
      {rooms.length > 0 && (
        <>
          <h3>Or copy another room</h3>
          <ItemForm
            fields={[{ name: 'source', label: 'Room', options: rooms }]}
            submitLabel="Copy"
            onSubmit={handleCopy}
          />
        </>
      )}
      {copyError && <p className="error">{copyError}</p>}
    </>
  )
}
