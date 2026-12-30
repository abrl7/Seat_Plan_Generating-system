import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router'
import { getReminders } from '../api.js'
import { formatDate, formatMoment } from '../dates.js'

const REFRESH_EVERY = 60_000 // milliseconds

// Exam dates whose students can't get their emails yet. Shown above every page.
export default function Reminders() {
  const { pathname } = useLocation()
  const [reminders, setReminders] = useState([])

  // Looks again after opening another page, and every minute.
  useEffect(() => {
    let ignore = false
    const load = () =>
      getReminders().then(
        (result) => !ignore && setReminders(result),
        () => {}, // The page itself already shows that something is wrong.
      )
    load()
    const timer = setInterval(load, REFRESH_EVERY)
    return () => {
      ignore = true
      clearInterval(timer)
    }
  }, [pathname])

  if (reminders.length === 0) return null
  return (
    <div className="notice warning no-print" role="status">
      <h2>Seat plans that need you</h2>
      <ul>
        {reminders.map((reminder) => (
          <li key={reminder.exam_day_id}>
            <Link to={`/exams/days/${reminder.exam_day_id}`}>
              {reminder.exam_name}, {formatDate(reminder.held_on)}
            </Link>
            : {reminder.problem}{' '}
            {reminder.is_late
              ? 'Students were not told their seats.'
              : `Emails go out on ${formatMoment(reminder.send_at)}.`}
          </li>
        ))}
      </ul>
    </div>
  )
}
