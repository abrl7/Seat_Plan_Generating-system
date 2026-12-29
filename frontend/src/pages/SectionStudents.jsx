import { useEffect, useState } from 'react'
import { listItems } from '../api.js'
import StudentList from '../components/StudentList.jsx'

// One section's students. Also loads the batch's other sections, so a student
// can be moved to one of them.
export default function SectionStudents({ item: section }) {
  const [sections, setSections] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let ignore = false
    listItems('sections', { batch_id: section.batch_id }).then(
      (result) => !ignore && setSections(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [section.batch_id])

  if (error) {
    return (
      <p className="error" role="alert">
        {error}
      </p>
    )
  }
  if (!sections) return <p>Loading…</p>
  return <StudentList section={section} siblingSections={sections} />
}
