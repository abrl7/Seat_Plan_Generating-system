import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { getPlanRoom } from '../api.js'
import { formatDate } from '../dates.js'
import { studentText } from '../routine.js'
import { seatGrid, styleOfPapers } from '../seatPlan.js'

// One room of a seat plan: who sits where, bench by bench.
export default function PlanRoom() {
  const { dayId, roomId } = useParams()
  const [room, setRoom] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let ignore = false
    getPlanRoom(dayId, roomId).then(
      (result) => !ignore && setRoom(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [dayId, roomId])

  if (error) {
    return (
      <p className="error" role="alert">
        {error} <Link to={`/exams/days/${dayId}`}>Back to the date</Link>
      </p>
    )
  }
  if (!room) return <p>Loading…</p>

  const styles = styleOfPapers(room.papers)
  const grid = seatGrid(room.benches, room.seats)
  const name = `${room.building_code} ${room.name}`
  const hasProblems = room.problems.never + room.problems.avoid > 0

  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        <Link to="/exams">All exams</Link>
        <Link to={`/exams/${room.exam_id}`}>{room.exam_name}</Link>
        <Link to={`/exams/days/${dayId}`}>{formatDate(room.held_on)}</Link>
        <span aria-current="page">{name}</span>
      </nav>
      <h2>{name}</h2>
      {room.is_outdated && (
        <div className="notice warning" role="alert">
          <p>
            <strong>This plan is out of date.</strong> Go back to the date to make a new
            one.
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
      {hasProblems && (
        <p className="hint">
          A red frame marks students who have the same paper as a neighbour.
        </p>
      )}
      <SeatGrid grid={grid} styles={styles} />

      <h3>Students ({room.student_count})</h3>
      <StudentTable grid={grid} seats={room.seats} styles={styles} />
    </>
  )
}

function PaperMark({ style }) {
  return <span className={`paper-mark ${style.color}`}>{style.letter}</span>
}

function SeatGrid({ grid, styles }) {
  // Every bench is equally wide, like in the seating engine.
  const mostSeats = Math.max(...grid.flat().map((bench) => bench?.students.length ?? 0))
  return (
    <div className="grid-scroll" tabIndex={0} role="group" aria-label="Seats">
      <table className="bench-grid" style={{ '--most-seats': mostSeats }}>
        <caption>Front of the room</caption>
        <tbody>
          {grid.map((row, r) => (
            <tr key={r}>
              {row.map((bench, c) => (
                <td key={c}>
                  {bench ? <Bench bench={bench} styles={styles} /> : <div className="aisle" />}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Bench({ bench, styles }) {
  return (
    <div className={bench.is_broken ? 'plan-bench broken' : 'plan-bench'}>
      <small>
        {bench.label}
        {bench.is_broken && ' broken'}
      </small>
      {!bench.is_broken && (
        <div className="plan-seats">
          {bench.students.map((student, index) => (
            <Seat key={index} student={student} style={styles.get(student?.paper_id)} />
          ))}
        </div>
      )}
    </div>
  )
}

function Seat({ student, style }) {
  if (!student) return <div className="plan-seat">–</div>
  return (
    <div
      className={`plan-seat ${style.color} ${student.broken_rule ? 'problem' : ''}`}
      title={student.full_name}
    >
      <strong>{style.letter}</strong> {student.roll_number}
    </div>
  )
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
