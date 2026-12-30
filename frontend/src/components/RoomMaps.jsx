import { Link } from 'react-router'
import { seatText } from '../layout.js'
import { paperName } from '../printing.js'
import { pairText } from '../routine.js'
import { styleOfPapers } from '../seatPlan.js'
import RoomMap from './RoomMap.jsx'

const roomName = (room) => `${room.building_code} ${room.name}`

const countSeats = (room) =>
  room.benches.reduce((total, bench) => total + (bench.is_broken ? 0 : bench.seats), 0)

// Every room of a plan as a small map. Each one opens the room.
export default function RoomMaps({ dayId, plan }) {
  const styles = styleOfPapers(plan.papers)
  const used = plan.rooms.filter((room) => room.student_count > 0)
  const empty = plan.rooms.filter((room) => room.student_count === 0)
  const linkTo = (room) => `/exams/days/${dayId}/rooms/${room.id}`

  return (
    <>
      <ul className="legend">
        {plan.papers
          .filter((paper) => paper.student_count > 0)
          .map((paper) => (
            <li key={paper.id}>
              <span className={`paper-dot ${styles.get(paper.id).color}`} />
              {paperName(paper)} <span className="hint">{paper.student_count}</span>
            </li>
          ))}
      </ul>
      <ul className="room-maps">
        {used.map((room) => {
          const pairs = room.problems.never + room.problems.avoid
          return (
            <li key={room.id}>
              <Link to={linkTo(room)}>
                <RoomMap benches={room.benches} seats={room.seats} styles={styles} />
                {roomName(room)}
              </Link>
              <div className="details">
                {room.student_count} of {seatText(countSeats(room))}
              </div>
              {pairs > 0 && (
                <div className="details error">{pairText(pairs)} with the same paper</div>
              )}
            </li>
          )
        })}
      </ul>
      {empty.length > 0 && (
        <details className="add">
          <summary>
            {empty.length === 1 ? '1 empty room' : `${empty.length} empty rooms`}
          </summary>
          <p className="room-links">
            {empty.map((room) => (
              <Link key={room.id} to={linkTo(room)}>
                {roomName(room)}
              </Link>
            ))}
          </p>
        </details>
      )}
    </>
  )
}
