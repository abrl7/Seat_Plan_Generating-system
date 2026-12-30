import { seatGrid } from '../seatPlan.js'

const SEAT = 10
const AISLE = 8
const SPACE = 5 // between benches
const TOP = 10 // for the line that marks the front of the room

// A small drawing of a room: one square for each seat, in the color of its paper. It
// is only an overview, so screen readers get the text next to it instead.
export default function RoomMap({ benches, seats, styles }) {
  const grid = seatGrid(benches, seats)
  const widths = grid[0].map((_, c) => {
    const most = Math.max(...grid.map((row) => row[c]?.students.length ?? 0))
    return most === 0 ? AISLE : most * SEAT
  })
  const lefts = widths.map((_, c) =>
    widths.slice(0, c).reduce((total, width) => total + width + SPACE, 0),
  )
  const width = lefts.at(-1) + widths.at(-1)
  const height = TOP + grid.length * (SEAT + SPACE) - SPACE

  return (
    <svg className="room-map" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <rect className="front" width={width} height="3" />
      {grid.map((row, r) =>
        row.map((bench, c) =>
          bench?.students.map((student, index) => (
            <rect
              key={`${c}-${index}`}
              className={bench.is_broken ? 'broken' : styles.get(student?.paper_id)?.color}
              x={lefts[c] + index * SEAT + 0.5}
              y={TOP + r * (SEAT + SPACE)}
              width={SEAT - 1}
              height={SEAT}
            />
          )),
        ),
      )}
    </svg>
  )
}
