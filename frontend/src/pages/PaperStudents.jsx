import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { addResit, getPaperStudents, listItems, removeResit } from '../api.js'
import ClashWarning from '../components/ClashWarning.jsx'
import SearchForm from '../components/SearchForm.jsx'
import { formatDate } from '../dates.js'

const placeOf = (student) =>
  `${student.course_code} ${student.intake_year}, Section ${student.section_name}`

// Everyone sitting one paper: resits first, then the batches.
export default function PaperStudents() {
  const { paperId } = useParams()
  const [paper, setPaper] = useState(null)
  const [error, setError] = useState('')

  const load = useCallback(() => getPaperStudents(paperId), [paperId])

  useEffect(() => {
    let ignore = false
    load().then(
      (result) => !ignore && setPaper(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [load])

  // Make a change, then load the list again.
  async function save(change) {
    try {
      await change()
      setPaper(await load())
      setError('')
    } catch (problem) {
      setError(problem.message)
    }
  }

  if (!paper) {
    return error ? (
      <p className="error" role="alert">
        {error} <Link to="/exams">All exams</Link>
      </p>
    ) : (
      <p>Loading…</p>
    )
  }

  const { resits, students } = paper
  const total = resits.filter((student) => student.is_active).length + students.length

  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        <Link to="/exams">All exams</Link>
        <Link to={`/exams/${paper.exam_id}`}>{paper.exam_name}</Link>
        <span aria-current="page">{paper.subject}</span>
      </nav>
      <h2>
        {paper.subject} {paper.code && `(${paper.code})`}
      </h2>
      <p className="hint">
        {formatDate(paper.held_on)} · {total === 1 ? '1 student' : `${total} students`}
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <ClashWarning clashes={paper.clashes} />

      <section>
        <h3>Resitting ({resits.length})</h3>
        {resits.length > 0 && (
          <ul className="items">
            {resits.map((student) => (
              <StudentRow
                key={student.id}
                student={student}
                note={!student.is_active && 'Left, so not counted'}
                action="Remove"
                onAction={() => save(() => removeResit(paper.id, student.id))}
              />
            ))}
          </ul>
        )}
        <AddResit
          paper={paper}
          onAdd={(student) => save(() => addResit(paper.id, student.id))}
        />
      </section>

      <section>
        <h3>From the batches ({students.length})</h3>
        {students.length > 0 && (
          <ul className="items">
            {students.map((student) => (
              <StudentRow key={student.id} student={student} />
            ))}
          </ul>
        )}
      </section>
    </>
  )
}

function StudentRow({ student, note, action, onAction }) {
  const [busy, setBusy] = useState(false)
  const name = `${student.roll_number} ${student.full_name}`

  async function handleClick() {
    setBusy(true)
    await onAction()
    setBusy(false)
  }

  return (
    <li>
      <div className="open">
        {name}
        <div className="details">
          {placeOf(student)}
          {note && ` · ${note}`}
        </div>
      </div>
      {action && (
        <button aria-label={`${action} ${name}`} disabled={busy} onClick={handleClick}>
          {action}
        </button>
      )}
    </li>
  )
}

function AddResit({ paper, onAdd }) {
  const [search, setSearch] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  async function handleSearch(text) {
    setSearch(text)
    setError('')
    setResult(null)
    if (!text) return
    try {
      setResult(await listItems('students', { search: text }))
    } catch (problem) {
      setError(problem.message)
    }
  }

  const resitting = new Set(paper.resits.map(({ id }) => id))
  const inBatch = new Set(paper.students.map(({ id }) => id))
  function noteFor(student) {
    if (resitting.has(student.id)) return 'Already added'
    if (inBatch.has(student.id)) return 'Sits it with their batch'
    return !student.is_active && 'Left'
  }

  return (
    <details className="add">
      <summary>Add a resitting student</summary>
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
      {result?.total === 0 && <p className="hint">No student matches.</p>}
      {result?.total > 0 && (
        <ul className="items">
          {result.items.map((student) => {
            const note = noteFor(student)
            return (
              <StudentRow
                key={student.id}
                student={student}
                note={note}
                action={note ? undefined : 'Add'}
                onAction={() => onAdd(student)}
              />
            )
          })}
        </ul>
      )}
      {result?.total > result?.items.length && (
        <p className="hint">
          Showing {result.items.length} of {result.total}. Type more to narrow it down.
        </p>
      )}
    </details>
  )
}
