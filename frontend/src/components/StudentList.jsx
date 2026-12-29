import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { createItem, deleteItem, listItems, updateItem } from '../api.js'
import ItemForm from './ItemForm.jsx'
import ItemRow from './ItemRow.jsx'

const FIELDS = [
  {
    name: 'roll_number',
    label: 'Roll number',
    type: 'text',
    maxLength: 30,
    pattern: '[A-Za-z0-9.\\/_\\-]+',
    title: 'Letters, numbers and . / _ - only',
  },
  { name: 'full_name', label: 'Full name', type: 'text', maxLength: 120 },
  {
    name: 'email',
    label: 'Email (optional)',
    type: 'email',
    maxLength: 254,
    optional: true,
  },
]

const STATUS_FIELD = {
  name: 'is_active',
  label: 'Status',
  options: [
    { value: true, label: 'Active' },
    { value: false, label: 'Left' },
  ],
}

// Students, 50 at a time, with a search box. With a section it shows and edits
// that section's students. Without one it searches every student this admin can
// reach, and each result links to its section.
export default function StudentList({ section, siblingSections }) {
  // The search and page are kept in the address, so a refresh and the browser's
  // back button work.
  const [params, setParams] = useSearchParams()
  const search = params.get('search') ?? ''
  const page = params.get('page') ?? '1'

  const [result, setResult] = useState(null) // null means still loading
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [addCount, setAddCount] = useState(0)

  const sectionId = section?.id
  const fetchStudents = useCallback(
    () =>
      listItems('students', {
        search,
        page,
        ...(sectionId && { section_id: sectionId }),
      }),
    [search, page, sectionId],
  )

  useEffect(() => {
    let ignore = false
    fetchStudents().then(
      (students) => {
        if (ignore) return
        setResult(students)
        setError('')
      },
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [fetchStudents])

  async function reload() {
    try {
      setResult(await fetchStudents())
      setError('')
    } catch (problem) {
      setError(problem.message)
    }
  }

  function goTo(next) {
    setNotice('')
    setParams(next)
  }

  function goToPage(nextPage) {
    goTo({ ...(search && { search }), page: nextPage })
  }

  async function handleCreate(values) {
    setNotice('')
    const student = await createItem('students', { ...values, section_id: section.id })
    await reload()
    // The new student can be on another page, so say that it worked.
    setNotice(`Added ${student.roll_number} ${student.full_name}.`)
    setAddCount((count) => count + 1)
  }

  async function handleUpdate(id, changes) {
    const student = await updateItem('students', id, changes)
    await reload()
    const target = siblingSections.find(({ id }) => id === student.section_id)
    setNotice(
      student.section_id === section.id
        ? ''
        : `Moved ${student.full_name} to Section ${target.name}.`,
    )
  }

  async function handleDelete(id) {
    await deleteItem('students', id)
    await reload()
    setNotice('')
  }

  const level = {
    fields: section && [
      ...FIELDS,
      {
        name: 'section_id',
        label: 'Section',
        options: siblingSections.map(({ id, name }) => ({ value: id, label: name })),
      },
      STATUS_FIELD,
    ],
    describe: (student) => `${student.roll_number} ${student.full_name}`,
    details: (student) =>
      [
        !section &&
          `${student.course_code}, ${student.intake_year} intake, Section ${student.section_name}`,
        student.email ?? 'No email',
        !student.is_active && 'Left',
      ]
        .filter(Boolean)
        .join(' · '),
    deleteNote:
      'Only do this for a student added by mistake. For one who left, change the status instead.',
  }

  return (
    <section>
      <h2>Students</h2>
      {/* The key resets the box when the search in the address changes. */}
      <SearchForm
        key={search}
        search={search}
        onSearch={(text) => goTo(text ? { search: text } : {})}
      />

      {/* Above the list, because the list can be 50 rows long. */}
      {section && (
        <details className="add">
          <summary>Add a student</summary>
          <ItemForm
            key={addCount}
            fields={FIELDS}
            submitLabel="Add"
            onSubmit={handleCreate}
          />
        </details>
      )}

      {error && (
        <p className="error" role="alert">
          {error} <button onClick={reload}>Try again</button>
        </p>
      )}
      {notice && (
        <div className="notice" role="status">
          <p>{notice}</p>
        </div>
      )}
      {!result && !error && <p>Loading…</p>}
      {result?.total === 0 && (
        <p className="hint">{search ? 'No student matches.' : 'No students yet.'}</p>
      )}
      {result?.total > 0 && (
        <>
          <ul className="items">
            {result.items.map((student) => (
              <ItemRow
                key={student.id}
                level={level}
                canEdit={Boolean(section)}
                item={student}
                linkTo={section ? undefined : linkToSection}
                onUpdate={handleUpdate}
                onDelete={handleDelete}
              />
            ))}
          </ul>
          <Pages result={result} onChange={goToPage} />
        </>
      )}
    </section>
  )
}

// Opens the student's section, already searched for this student.
function linkToSection(student) {
  const ids = [
    student.faculty_id,
    student.department_id,
    student.course_id,
    student.batch_id,
    student.section_id,
  ]
  const search = new URLSearchParams({ search: student.roll_number })
  return `/structure/${ids.join('/')}?${search}`
}

function SearchForm({ search, onSearch }) {
  const [text, setText] = useState(search)

  function handleSubmit(event) {
    event.preventDefault()
    onSearch(text.trim())
  }

  return (
    <form role="search" className="search" onSubmit={handleSubmit}>
      <input
        type="search"
        aria-label="Search by roll number or name"
        placeholder="Roll number or name"
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      <button type="submit">Search</button>
      {search && (
        <button type="button" onClick={() => onSearch('')}>
          Show all
        </button>
      )}
    </form>
  )
}

function Pages({ result, onChange }) {
  const { page, page_size, total, items } = result
  const first = (page - 1) * page_size + 1
  const last = first + items.length - 1
  return (
    <nav className="pages" aria-label="Pages">
      <span>
        {total > page_size
          ? `${first}–${last} of ${total}`
          : `${total} ${total === 1 ? 'student' : 'students'}`}
      </span>
      {total > page_size && (
        <div className="actions">
          <button disabled={page === 1} onClick={() => onChange(page - 1)}>
            Previous
          </button>
          <button disabled={last === total} onClick={() => onChange(page + 1)}>
            Next
          </button>
        </div>
      )}
    </nav>
  )
}
