import { useState } from 'react'
import { Link } from 'react-router'
import { findPlanStudents } from '../api.js'
import SearchForm from './SearchForm.jsx'

// Find where a student sits.
export default function FindStudent({ dayId }) {
  const [search, setSearch] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  async function handleSearch(text) {
    setSearch(text)
    setError('')
    setResult(null)
    if (!text) return
    try {
      setResult(await findPlanStudents(dayId, text))
    } catch (problem) {
      setError(problem.message)
    }
  }

  return (
    <>
      <h2>Find a student</h2>
      <SearchForm
        key={search}
        search={search}
        clearLabel="Clear"
        onSearch={handleSearch}
      />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {result?.total === 0 && <p className="hint">Nobody in this plan matches.</p>}
      {result?.total > 0 && (
        <ul className="items">
          {result.items.map((student) => (
            <li key={student.student_id} className="opens">
              <div className="open">
                <Link
                  to={`/exams/days/${dayId}/rooms/${student.room_id}?student=${student.student_id}`}
                >
                  {student.roll_number} {student.full_name}
                </Link>
                <div className="details">
                  {student.building_code} {student.room_name} · Bench {student.bench}, seat{' '}
                  {student.seat_number} · {student.subject}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      {result?.total > result?.items.length && (
        <p className="hint">
          Showing {result.items.length} of {result.total}. Type more to narrow it down.
        </p>
      )}
    </>
  )
}
