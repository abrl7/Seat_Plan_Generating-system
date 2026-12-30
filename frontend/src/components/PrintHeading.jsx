import { formatDate, formatTime } from '../dates.js'

// The top of every printed page. With a room, it is about that room only.
export default function PrintHeading({ plan, room }) {
  return (
    <header className="print-heading">
      <h2>{room ? `Room ${room.name}, ${room.building_name}` : plan.exam_name}</h2>
      <p>
        {room && `${plan.exam_name} · `}
        {formatDate(plan.held_on)} · {formatTime(plan.start_time)}
      </p>
    </header>
  )
}
