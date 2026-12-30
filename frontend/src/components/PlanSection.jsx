import { useState } from 'react'
import { Link } from 'react-router'
import { getPlanAsExcel } from '../api.js'
import { formatMoment } from '../dates.js'
import { studentText } from '../routine.js'
import ConfirmButton from './ConfirmButton.jsx'
import FindStudent from './FindStudent.jsx'
import ItemForm from './ItemForm.jsx'

const RULES = [
  { value: 'never', label: 'Never' },
  { value: 'avoid', label: 'Avoid if possible' },
  { value: 'allow', label: 'Allow' },
]

// The values of a dropdown are always text, so yes and no are "true" and "false".
const FIELDS = [
  {
    name: 'fill_order',
    label: 'Seat students',
    options: [
      { value: 'column', label: 'Column by column' },
      { value: 'row', label: 'Row by row' },
      { value: 'zigzag', label: 'Zigzag' },
      { value: 'block', label: 'Block by block' },
    ],
  },
  { name: 'side_rule', label: 'Same paper side by side', options: RULES },
  { name: 'front_rule', label: 'Same paper in front or behind', options: RULES },
  { name: 'diagonal_rule', label: 'Same paper diagonally', options: RULES },
  {
    name: 'leave_gap',
    label: 'Seats on a bench',
    options: [
      { value: 'false', label: 'Use every seat' },
      { value: 'true', label: 'Leave a gap between students' },
    ],
  },
  {
    name: 'use_all_rooms',
    label: 'Rooms',
    options: [
      { value: 'false', label: 'Use as few as possible' },
      { value: 'true', label: 'Spread over all chosen rooms' },
    ],
  },
]

const DEFAULTS = {
  fill_order: 'column',
  side_rule: 'never',
  front_rule: 'avoid',
  diagonal_rule: 'allow',
  leave_gap: false,
  use_all_rooms: false,
}

const pairText = (count) => (count === 1 ? '1 pair' : `${count} pairs`)

// The seat plan of a date: make it, see how good it is, open its rooms, publish it.
export default function PlanSection({ day, plan, actions }) {
  const [makeCount, setMakeCount] = useState(0)

  async function handleMake(settings) {
    await actions.make(settings)
    setMakeCount((count) => count + 1)
  }

  const form = (
    <ItemForm
      key={makeCount}
      fields={FIELDS}
      initial={textValues(plan?.settings ?? DEFAULTS)}
      submitLabel={plan ? 'Replace the plan' : 'Make the seat plan'}
      onSubmit={handleMake}
    />
  )
  if (!plan) {
    return (
      <section>
        <h2>Seat plan</h2>
        <p className="hint">Uses the rooms saved above.</p>
        {form}
      </section>
    )
  }

  const isPublished = Boolean(plan.published_at)
  return (
    <section>
      <h2>Seat plan: {isPublished ? 'published' : 'draft'}</h2>
      <PlanStatus plan={plan} onUpdate={actions.update} />
      <ul className="items">
        {plan.rooms.map((room) => (
          <li key={room.id}>
            <div className="open">
              <Link to={`/exams/days/${day.id}/rooms/${room.id}`}>
                {room.building_code} {room.name}
              </Link>
              <div className="details">{describeRoom(room)}</div>
            </div>
          </li>
        ))}
      </ul>
      <FindStudent dayId={day.id} />
      {isPublished && <PrintLinks day={day} />}
      {isPublished && (
        <>
          <h3>Tell the students</h3>
          <p>
            <Link to={`/exams/days/${day.id}/emails`}>Emails to students</Link>
          </p>
        </>
      )}

      <h3>{isPublished ? 'Change the plan' : 'Publish'}</h3>
      {isPublished ? (
        <ConfirmButton
          label="Unpublish"
          kind="danger"
          question="Unpublish this plan? Students may already know their seats. Publish it again after your changes."
          onConfirm={actions.unpublish}
        />
      ) : (
        <>
          <p className="hint">
            {plan.is_outdated
              ? 'Update the plan before you publish it.'
              : 'Publishing locks the plan, and the papers and rooms of this date. Then you can print it.'}
          </p>
          {!plan.is_outdated && (
            <ConfirmButton
              label="Publish"
              question={publishQuestion(plan.problems)}
              onConfirm={actions.publish}
            />
          )}
          <details className="add">
            <summary>Make a new plan</summary>
            <p className="hint">Uses the rooms saved above, and replaces this plan.</p>
            {plan.moved_count > 0 && (
              <p className="error">
                This undoes your changes by hand: {studentText(plan.moved_count)} moved.
              </p>
            )}
            {form}
          </details>
          <ConfirmButton
            label="Delete the plan"
            kind="danger"
            question="Delete this seat plan?"
            onConfirm={actions.remove}
          />
        </>
      )}
    </section>
  )
}

function PrintLinks({ day }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // A plain link couldn't show an error message, so we get the file first and then
  // let the browser save it.
  async function handleExcel() {
    setBusy(true)
    setError('')
    try {
      const url = URL.createObjectURL(await getPlanAsExcel(day.id))
      const link = document.createElement('a')
      link.href = url
      link.download = `seat-plan-${day.held_on}.xlsx`
      link.click()
      // Later, because some browsers are still reading the file.
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (problem) {
      setError(problem.message)
    }
    setBusy(false)
  }

  const path = `/exams/days/${day.id}/print`
  return (
    <>
      <h3>Print and export</h3>
      <ul className="items">
        <li>
          <div className="open">
            <Link to={`${path}/notice`}>Notice board list</Link>
            <div className="details">All roll numbers by room, without names</div>
          </div>
        </li>
        <li>
          <div className="open">
            <Link to={`${path}/doors`}>Room door pages</Link>
            <div className="details">The benches of each room, without names</div>
          </div>
        </li>
        <li>
          <div className="open">
            <Link to={`${path}/attendance`}>Attendance sheets</Link>
            <div className="details">For invigilators, with names and signatures</div>
          </div>
        </li>
        <li>
          <div className="open">
            Excel file
            <div className="details">For the exam office, with names</div>
          </div>
          <button disabled={busy} onClick={handleExcel}>
            Download
          </button>
        </li>
      </ul>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </>
  )
}

function publishQuestion({ never, avoid }) {
  const count = never + avoid
  return count === 0
    ? 'Publish this plan?'
    : `Publish this plan, although ${pairText(count)} of neighbours ${count === 1 ? 'has' : 'have'} the same paper?`
}

const textValues = (settings) =>
  Object.fromEntries(Object.entries(settings).map(([name, value]) => [name, String(value)]))

function describeRoom({ student_count, problems }) {
  if (student_count === 0) return 'Empty'
  const count = problems.never + problems.avoid
  return [studentText(student_count), count > 0 && `${pairText(count)} with the same paper`]
    .filter(Boolean)
    .join(' · ')
}

function describeChanges({ to_seat, to_remove }) {
  if (to_seat + to_remove === 0) return 'Papers, rooms or student lists have changed.'
  return [
    to_seat > 0 && `${studentText(to_seat)} without a seat.`,
    to_remove > 0 && `${studentText(to_remove)} no longer needing one.`,
  ]
    .filter(Boolean)
    .join(' ')
}

function PlanStatus({ plan, onUpdate }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { never, avoid } = plan.problems

  async function handleUpdate() {
    setBusy(true)
    setError('')
    try {
      await onUpdate()
    } catch (problem) {
      setError(problem.message)
    }
    setBusy(false)
  }

  return (
    <>
      {plan.is_outdated && (
        <div className="notice warning" role="alert">
          <p>
            <strong>This plan is out of date.</strong> {describeChanges(plan)}{' '}
            {plan.published_at
              ? 'Unpublish it, update it, and publish it again.'
              : 'Updating keeps everyone else in their seat.'}
          </p>
          {!plan.published_at && (
            <div className="actions">
              <button className="primary" disabled={busy} onClick={handleUpdate}>
                {plan.to_seat > 0 ? 'Seat new students' : 'Update the plan'}
              </button>
            </div>
          )}
          {error && <p className="error">{error}</p>}
        </div>
      )}
      {never > 0 && (
        <div className="notice warning">
          <p>
            <strong>{pairText(never)} of neighbours with the same paper</strong> where you
            chose “never”. More rooms, or more different papers, would keep them apart.
          </p>
        </div>
      )}
      <p className="hint">
        {plan.published_at
          ? `Published on ${formatMoment(plan.published_at)}.`
          : `Made on ${formatMoment(plan.created_at)}.`}{' '}
        {avoid > 0
          ? `${pairText(avoid)} with the same paper where you chose “avoid”.`
          : never === 0 && 'It follows all your rules.'}
      </p>
    </>
  )
}
