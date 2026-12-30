import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { getPlanForPrinting } from '../api.js'
import AttendanceSheets from '../components/AttendanceSheets.jsx'
import DoorPages from '../components/DoorPages.jsx'
import NoticeBoard from '../components/NoticeBoard.jsx'
import PageHeader, { PageError } from '../components/PageHeader.jsx'
import { formatDate } from '../dates.js'

const KINDS = {
  notice: { title: 'Notice board list', Pages: NoticeBoard, paper: 'A4 portrait' },
  doors: { title: 'Room door pages', Pages: DoorPages, paper: 'A4 landscape' },
  attendance: {
    title: 'Attendance sheets',
    Pages: AttendanceSheets,
    paper: 'A4 portrait',
  },
}

// Shows what will be printed. The browser does the printing, and can also save a
// PDF. Everything with the class "no-print" stays on the screen.
export default function PrintPlan() {
  const { dayId, kind } = useParams()
  const { title, Pages, paper } = KINDS[kind] ?? {}
  const [plan, setPlan] = useState(null)
  const [error, setError] = useState('')
  const [roomId, setRoomId] = useState('') // empty for all rooms

  useEffect(() => {
    let ignore = false
    getPlanForPrinting(dayId).then(
      (result) => !ignore && setPlan(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [dayId])

  // Browsers suggest the page title as the name of the PDF.
  useEffect(() => {
    if (!plan || !title) return
    const before = document.title
    document.title = `${title} ${plan.held_on}`
    return () => {
      document.title = before
    }
  }, [plan, title])

  if (error || !Pages) {
    return (
      <PageError
        message={error || 'This page does not exist.'}
        to={`/exams/days/${dayId}`}
        label="Back to the date"
      />
    )
  }
  if (!plan) return <p>Loading…</p>

  const rooms = plan.rooms.filter((room) => !roomId || room.id === Number(roomId))
  return (
    <>
      <style>{`@page { size: ${paper}; margin: 10mm; }`}</style>
      <div className="no-print">
        <PageHeader
          title={title}
          trail={[
            { to: '/exams', label: 'All exams' },
            { to: `/exams/${plan.exam_id}`, label: plan.exam_name },
            { to: `/exams/days/${dayId}`, label: formatDate(plan.held_on) },
          ]}
        />
        {plan.is_outdated && (
          <div className="notice warning" role="alert">
            <p>
              <strong>This plan is out of date.</strong> Update and publish it again before
              you print.
            </p>
          </div>
        )}
        <div className="actions">
          <select
            aria-label="Rooms to print"
            value={roomId}
            onChange={(event) => setRoomId(event.target.value)}
          >
            <option value="">All rooms</option>
            {plan.rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.building_code} {room.name}
              </option>
            ))}
          </select>
          <button className="primary" onClick={() => window.print()}>
            Print or save as PDF
          </button>
        </div>
        <p className="hint">Prints on {paper}. This is what it looks like:</p>
      </div>
      <Pages plan={{ ...plan, rooms }} />
    </>
  )
}
