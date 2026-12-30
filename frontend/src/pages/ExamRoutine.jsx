import { useCallback, useEffect, useState } from 'react'
import {
  createItem,
  deleteItem,
  listExamBatches,
  getRoutine,
  updateItem,
} from '../api.js'
import ClashWarning from '../components/ClashWarning.jsx'
import ItemForm from '../components/ItemForm.jsx'
import ItemRow from '../components/ItemRow.jsx'
import { formatDate, formatTime } from '../dates.js'
import { seatText } from '../layout.js'
import { countDay, countPaper, statusOfDay, studentText } from '../routine.js'

const batchName = (batch) => `${batch.course_code} ${batch.intake_year}`

const DAY_LEVEL = {
  fields: [{ name: 'held_on', label: 'Date', type: 'date' }],
  describe: (day) => formatDate(day.held_on),
  details: (day) =>
    [
      studentText(countDay(day)),
      day.room_count === 0
        ? 'no rooms yet'
        : `${seatText(day.seat_count)} in ${day.room_count === 1 ? '1 room' : `${day.room_count} rooms`}`,
      day.room_count > 0 && day.seat_count < countDay(day) && 'not enough seats',
    ]
      .filter(Boolean)
      .join(' · '),
  deleteNote: 'Its papers will be deleted too.',
}

// One exam: its dates, the papers on each date, and the batches sitting them.
export default function ExamRoutine({ item: exam }) {
  const [data, setData] = useState(null) // { days, batches }
  const [error, setError] = useState('')
  const [addCount, setAddCount] = useState(0)

  const load = useCallback(async () => {
    const [days, batches] = await Promise.all([
      getRoutine(exam.id),
      listExamBatches(exam.id),
    ])
    return { days, batches }
  }, [exam.id])

  useEffect(() => {
    let ignore = false
    load().then(
      (result) => !ignore && setData(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [load])

  // Make a change, then load the routine again.
  async function save(change) {
    await change()
    try {
      setData(await load())
      setError('')
    } catch (problem) {
      setError(problem.message)
    }
  }

  async function handleAddDay(values) {
    await save(() => createItem('exam-days', { ...values, exam_id: exam.id }))
    setAddCount((count) => count + 1)
  }

  return (
    <section>
      <p className="hint">
        Starts at {formatTime(exam.start_time)}. Open a date to choose its rooms and make its
        seat plan. Open a paper to see its students or add resitting ones.
      </p>
      {error && (
        <p className="error" role="alert">
          {error} <button onClick={() => save(() => {})}>Try again</button>
        </p>
      )}
      {!data && !error && <p>Loading…</p>}
      {data?.days.length === 0 && <p className="hint">No dates yet. Add the first exam date below.</p>}
      {data?.days.length > 0 && (
        <ul className="items days">
          {data.days.map((day) => (
            <ItemRow
              key={day.id}
              level={DAY_LEVEL}
              canEdit
              linkTo={() => `/exams/days/${day.id}`}
              item={day}
              status={statusOfDay(day)}
              onUpdate={(id, changes) => save(() => updateItem('exam-days', id, changes))}
              onDelete={(id) => save(() => deleteItem('exam-days', id))}
            >
              <Papers day={day} batches={data.batches} save={save} />
            </ItemRow>
          ))}
        </ul>
      )}

      {data && (
        <>
          <h2>Add a date</h2>
          <ItemForm
            key={addCount}
            fields={DAY_LEVEL.fields}
            submitLabel="Add"
            onSubmit={handleAddDay}
          />
        </>
      )}
    </section>
  )
}

function describePaper(paper) {
  const parts = [paper.batches.map(batchName).join(', '), studentText(countPaper(paper))]
  if (paper.resit_count > 0) parts.push(`${paper.resit_count} resitting`)
  return parts.join(' · ')
}

function Papers({ day, batches, save }) {
  const [addCount, setAddCount] = useState(0)

  // A batch can't sit two papers on one date, so those are shown but disabled.
  // The server checks this too, and also looks at other exams.
  const paperOf = new Map(
    day.papers.flatMap((paper) => paper.batches.map((batch) => [batch.id, paper])),
  )
  function fieldsFor(paperId) {
    const options = batches.map((batch) => {
      const other = paperOf.get(batch.id)
      const isTaken = other && other.id !== paperId
      return {
        value: batch.id,
        label: `${batchName(batch)}, ${isTaken ? `has ${other.subject}` : studentText(batch.student_count)}`,
        disabled: isTaken,
      }
    })
    return [
      {
        name: 'subject',
        label: 'Paper',
        type: 'text',
        maxLength: 120,
        placeholder: 'Engineering Mathematics',
      },
      {
        name: 'code',
        label: 'Code (optional)',
        type: 'text',
        maxLength: 20,
        pattern: '[A-Za-z0-9\\-]+',
        title: 'Letters, numbers and hyphens only',
        optional: true,
      },
      { name: 'batch_ids', label: 'Batches', type: 'checkboxes', options },
    ]
  }

  // The browser can check text boxes by itself, but not a list of checkboxes.
  function checkBatches(values) {
    if (values.batch_ids.length === 0) throw new Error('Choose at least one batch.')
  }

  async function handleAdd(values) {
    checkBatches(values)
    await save(() => createItem('papers', { ...values, exam_day_id: day.id }))
    setAddCount((count) => count + 1)
  }

  async function handleUpdate(id, changes) {
    checkBatches(changes)
    await save(() => updateItem('papers', id, changes))
  }

  return (
    <>
      <ClashWarning clashes={day.clashes} />
      {day.papers.length > 0 && (
        <ul className="items">
          {day.papers.map((paper) => (
            <ItemRow
              key={paper.id}
              level={{
                fields: fieldsFor(paper.id),
                describe: ({ subject, code }) => (code ? `${subject} (${code})` : subject),
                details: () => describePaper(paper),
              }}
              canEdit
              linkTo={() => `/exams/papers/${paper.id}`}
              item={{ ...paper, batch_ids: paper.batches.map(({ id }) => id) }}
              onUpdate={handleUpdate}
              onDelete={(id) => save(() => deleteItem('papers', id))}
            />
          ))}
        </ul>
      )}
      <details className="add" open={day.papers.length === 0}>
        <summary>Add a paper</summary>
        <ItemForm
          key={addCount}
          fields={fieldsFor(null)}
          submitLabel="Add"
          onSubmit={handleAdd}
        />
      </details>
    </>
  )
}
