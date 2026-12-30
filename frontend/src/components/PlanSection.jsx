import { useState } from 'react'
import { Link } from 'react-router'
import { getPlanAsExcel } from '../api.js'
import { formatMoment } from '../dates.js'
import { pairText, studentText } from '../routine.js'
import { nextAction } from '../steps.js'
import ConfirmButton from './ConfirmButton.jsx'
import FindStudent from './FindStudent.jsx'
import ItemForm from './ItemForm.jsx'
import RoomMaps from './RoomMaps.jsx'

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

// The seat plan of a date: make it, see how good it is, open its rooms, change it.
// Once there is a plan, the form for the rooms moves down, below the plan.
export default function PlanSection({ day, plan, emails, roomsForm, actions }) {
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
        <h2 id="plan" tabIndex={-1}>
          Seat plan
        </h2>
        <p className="hint">Uses the rooms saved above.</p>
        {form}
      </section>
    )
  }

  const isPublished = Boolean(plan.published_at)
  return (
    <>
      <section>
        <h2 id="plan" tabIndex={-1}>
          Seat plan: {isPublished ? 'published' : 'draft'}
        </h2>
        <PlanStatus plan={plan} onUpdate={actions.update} />
        {/* The main button for the emails is in the next step, above. */}
        {isPublished && nextAction(day, plan, emails)?.key !== 'emails' && (
          <p>
            <Link className="button" to={`/exams/days/${day.id}/emails`}>
              Emails to students
            </Link>
          </p>
        )}
        <RoomMaps dayId={day.id} plan={plan} />
      </section>

      <div className="side-by-side">
        <section>
          <FindStudent dayId={day.id} />
        </section>
        {isPublished && (
          <section>
            <PrintLinks day={day} />
          </section>
        )}
      </div>

      <section>
        <h2>Change the plan</h2>
        <details className="add">
          <summary>Rooms</summary>
          <div id="rooms" tabIndex={-1}>
            {roomsForm}
          </div>
        </details>
        {!isPublished && (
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
        )}
        {isPublished ? (
          <ConfirmButton
            label="Unpublish"
            kind="danger"
            question="Unpublish this plan? Students may already know their seats. Publish it again after your changes."
            onConfirm={actions.unpublish}
          />
        ) : (
          <ConfirmButton
            label="Delete the plan"
            kind="danger"
            question="Delete this seat plan?"
            onConfirm={actions.remove}
          />
        )}
      </section>
    </>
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
      <h2>Print and export</h2>
      <ul className="items">
        <li className="opens">
          <div className="open">
            <Link to={`${path}/notice`}>Notice board list</Link>
            <div className="details">All roll numbers by room, without names</div>
          </div>
        </li>
        <li className="opens">
          <div className="open">
            <Link to={`${path}/doors`}>Room door pages</Link>
            <div className="details">The benches of each room, without names</div>
          </div>
        </li>
        <li className="opens">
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

const textValues = (settings) =>
  Object.fromEntries(Object.entries(settings).map(([name, value]) => [name, String(value)]))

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
