import { useEffect, useState } from 'react'
import { listItems } from '../api.js'
import { formatTime } from '../dates.js'
import { useUser } from '../useUser.js'
import ExamRoutine from './ExamRoutine.jsx'
import Explorer from './Explorer.jsx'

const NAME = {
  name: 'name',
  label: 'Name',
  type: 'text',
  maxLength: 120,
  placeholder: 'First Term 2027',
}
const START_TIME = { name: 'start_time', label: 'Start time', type: 'time' }

// Describes the exam list for the Explorer page, as levels.js does for others.
// It is built here because it needs the list of faculties.
function examLevel(user, faculties) {
  const isSuperAdmin = user.role === 'super_admin'
  const facultyName = (id) => faculties.find((faculty) => faculty.id === id)?.name
  return {
    path: 'exams',
    singular: 'exam',
    plural: 'Exams',
    // A faculty admin's exams are always internal and in their own faculty.
    newItem: isSuperAdmin ? {} : { faculty_id: user.faculty_id },
    fields: isSuperAdmin
      ? [
          NAME,
          START_TIME,
          {
            name: 'kind',
            label: 'Kind',
            options: [
              { value: 'internal', label: 'Internal' },
              { value: 'board', label: 'Board' },
            ],
          },
          {
            name: 'faculty_id',
            label: 'Faculty',
            options: faculties.map(({ id, name }) => ({ value: id, label: name })),
            showIf: (values) => values.kind === 'internal',
          },
        ]
      : [NAME, START_TIME],
    editFields: [NAME, START_TIME],
    describe: (exam) => exam.name,
    details: (exam) =>
      [
        exam.kind === 'board' ? 'Board exam' : `Internal, ${facultyName(exam.faculty_id)}`,
        `starts at ${formatTime(exam.start_time)}`,
      ].join(' · '),
    hint: 'Open an exam to add its dates and papers.',
  }
}

export default function Exams() {
  const user = useUser()
  const [levels, setLevels] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let ignore = false
    listItems('faculties').then(
      (faculties) => !ignore && setLevels([examLevel(user, faculties)]),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [user])

  if (error) {
    return (
      <p className="error" role="alert">
        {error}
      </p>
    )
  }
  if (!levels) return <p>Loading…</p>
  return (
    <Explorer
      basePath="/exams"
      rootLabel="All exams"
      levels={levels}
      Detail={ExamRoutine}
    />
  )
}
