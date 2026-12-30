import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { getPlanRoom, movePlanStudent } from '../api.js'
import PageHeader, { PageError } from '../components/PageHeader.jsx'
import SeatGrid from '../components/SeatGrid.jsx'
import { formatDate } from '../dates.js'
import { studentText } from '../routine.js'
import { neighbourRooms, seatGrid, styleOfPapers } from '../seatPlan.js'

const roomName = (room) => `${room.building_code} ${room.name}`

// One room of a seat plan: who sits where, bench by bench. In a draft, students
// can be moved: choose one, then choose another seat. The choice is kept while you
// go to another room, which is how a student moves between rooms.
export default function PlanRoom() {
  const { dayId, roomId } = useParams()
  const [searchParams] = useSearchParams()
  const foundId = Number(searchParams.get('student')) // from "Find a student"
  const navigate = useNavigate()
  const [room, setRoom] = useState(null)
  const [error, setError] = useState('')
  const [chosen, setChosen] = useState(null) // the student who will move
  const [lastMove, setLastMove] = useState(null) // { text, warning, undo }
  const [moveError, setMoveError] = useState('')
  const [moving, setMoving] = useState(false)

  const load = useCallback(() => getPlanRoom(dayId, roomId), [dayId, roomId])

  useEffect(() => {
    let ignore = false
    load().then(
      (result) => {
        if (ignore) return
        setRoom(result)
        setError('')
        const found = result.seats.find(({ student_id }) => student_id === foundId)
        if (found) setChosen({ ...found, room_id: result.id })
      },
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [load, foundId])

  // A big room doesn't fit on the screen, so show the student who was searched for.
  const isLoaded = room?.id === Number(roomId)
  useEffect(() => {
    if (!isLoaded || !foundId) return
    document
      .querySelector('.plan-seat.chosen')
      ?.scrollIntoView({ block: 'center', inline: 'center' })
  }, [isLoaded, foundId])

  if (error) {
    return (
      <PageError message={error} to={`/exams/days/${dayId}`} label="Back to the date" />
    )
  }
  // While another room loads, the old one must not be shown under its address.
  if (!isLoaded) return <p>Loading…</p>

  async function move(student, seat, text, undo) {
    setMoving(true)
    setMoveError('')
    try {
      const { same_paper } = await movePlanStudent(dayId, student.student_id, {
        version: room.version,
        ...seat,
      })
      setLastMove({
        text,
        warning:
          same_paper.length > 0 &&
          `${same_paper.join(' and ')} now ${same_paper.length === 1 ? 'has' : 'have'} the same paper as a neighbour.`,
        undo,
      })
      setChosen(null)
    } catch (problem) {
      setMoveError(problem.message)
    }
    // Also after an error, because someone else may have changed the plan.
    try {
      setRoom(await load())
    } catch (problem) {
      setError(problem.message)
    }
    setMoving(false)
  }

  function handleChoose(student, position) {
    if (moving) return
    if (!chosen) {
      setChosen({ ...student, room_id: room.id })
      setLastMove(null)
      setMoveError('')
    } else if (student?.student_id === chosen.student_id) {
      setChosen(null)
    } else {
      const { room_id, row_number, column_number, seat_number } = chosen
      move(
        chosen,
        { room_id: room.id, ...position },
        student
          ? `${chosen.roll_number} and ${student.roll_number} swapped seats.`
          : `${chosen.roll_number} moved to ${roomName(room)}.`,
        // Going back to the old seat also undoes a swap.
        { student: chosen, seat: { room_id, row_number, column_number, seat_number } },
      )
    }
  }

  const { previous, next } = neighbourRooms(room.rooms, room.id)
  const styles = styleOfPapers(room.papers)
  const grid = seatGrid(room.benches, room.seats)
  const hasProblems = room.problems.never + room.problems.avoid > 0

  return (
    <>
      <PageHeader
        title={roomName(room)}
        trail={[
          { to: '/exams', label: 'All exams' },
          { to: `/exams/${room.exam_id}`, label: room.exam_name },
          { to: `/exams/days/${dayId}`, label: formatDate(room.held_on) },
        ]}
      />
      {(previous || next) && (
        <nav aria-label="Rooms of this plan" className="room-nav">
          {previous && (
            <Link className="button" to={`/exams/days/${dayId}/rooms/${previous.id}`}>
              Previous: {roomName(previous)}
            </Link>
          )}
          {next && (
            <Link className="button" to={`/exams/days/${dayId}/rooms/${next.id}`}>
              Next: {roomName(next)}
            </Link>
          )}
        </nav>
      )}
      {room.is_outdated && (
        <div className="notice warning" role="alert">
          <p>
            <strong>This plan is out of date.</strong> Go back to the date to update it.
          </p>
        </div>
      )}
      <ul className="legend">
        {room.papers
          .filter((paper) => paper.student_count > 0)
          .map((paper) => (
            <li key={paper.id}>
              <PaperMark style={styles.get(paper.id)} /> {paper.subject}{' '}
              {paper.code && `(${paper.code}) `}
              <span className="hint">{studentText(paper.student_count)}</span>
            </li>
          ))}
      </ul>
      <p className="hint">
        {room.is_published
          ? 'This plan is published, so nobody can be moved.'
          : 'To move a student, choose them and then another seat.'}
        {hasProblems &&
          ' A red frame marks students who have the same paper as a neighbour.'}
      </p>
      <SeatGrid
        grid={grid}
        styles={styles}
        selectedId={chosen?.student_id}
        onChoose={room.is_published ? undefined : handleChoose}
      />

      <div className="move-bar" role="status">
        {moveError && <p className="error">{moveError}</p>}
        {chosen && (
          <>
            <p>
              <strong>{chosen.roll_number}</strong> {chosen.full_name}
              {!room.is_published && '. Now choose an empty seat, or a student to swap with.'}
            </p>
            <div className="actions">
              {!room.is_published && room.rooms.length > 1 && (
                <select
                  aria-label="Go to another room"
                  value={room.id}
                  onChange={(event) =>
                    navigate(`/exams/days/${dayId}/rooms/${event.target.value}`)
                  }
                >
                  {room.rooms.map((other) => (
                    <option key={other.id} value={other.id}>
                      {roomName(other)}
                    </option>
                  ))}
                </select>
              )}
              <button onClick={() => setChosen(null)}>Cancel</button>
            </div>
          </>
        )}
        {!chosen && lastMove && (
          <>
            <p>
              {lastMove.text}{' '}
              {lastMove.warning && <span className="error">{lastMove.warning}</span>}
            </p>
            {lastMove.undo && (
              <button
                disabled={moving}
                onClick={() =>
                  move(lastMove.undo.student, lastMove.undo.seat, 'Undone.', null)
                }
              >
                Undo
              </button>
            )}
          </>
        )}
      </div>

      <h2>Students ({room.student_count})</h2>
      <StudentTable grid={grid} seats={room.seats} styles={styles} />
    </>
  )
}

function PaperMark({ style }) {
  return <span className={`paper-mark ${style.color}`}>{style.letter}</span>
}

function StudentTable({ grid, seats, styles }) {
  return (
    <div className="grid-scroll">
      <table className="student-table">
        <thead>
          <tr>
            <th scope="col">Roll number</th>
            <th scope="col">Name</th>
            <th scope="col">Bench</th>
            <th scope="col">Seat</th>
            <th scope="col">Paper</th>
          </tr>
        </thead>
        <tbody>
          {seats.map((seat) => (
            <tr key={seat.student_id}>
              <td>{seat.roll_number}</td>
              <td>{seat.full_name}</td>
              <td>{grid[seat.row_number - 1][seat.column_number - 1].label}</td>
              <td>{seat.seat_number}</td>
              <td>
                <PaperMark style={styles.get(seat.paper_id)} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
