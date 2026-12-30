import { useState } from 'react'
import { Link } from 'react-router'
import { formatMoment } from '../dates.js'
import { studentText } from '../routine.js'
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

// The seat plan of a date: make it, see how good it is, and open its rooms.
export default function PlanSection({ dayId, plan, onMake, onDelete }) {
  const [confirming, setConfirming] = useState(false)
  const [error, setError] = useState('')
  const [makeCount, setMakeCount] = useState(0)

  async function handleMake(settings) {
    await onMake(settings)
    setMakeCount((count) => count + 1)
  }

  async function handleDelete() {
    setError('')
    try {
      await onDelete()
    } catch (problem) {
      setError(problem.message)
    }
    setConfirming(false)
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
  return (
    <section>
      <h2>Seat plan</h2>
      {!plan && (
        <>
          <p className="hint">Uses the rooms saved above.</p>
          {form}
        </>
      )}
      {plan && (
        <>
          <PlanStatus plan={plan} />
          <ul className="items">
            {plan.rooms.map((room) => (
              <li key={room.id}>
                <div className="open">
                  {room.student_count > 0 ? (
                    <Link to={`/exams/days/${dayId}/rooms/${room.id}`}>
                      {room.building_code} {room.name}
                    </Link>
                  ) : (
                    `${room.building_code} ${room.name}`
                  )}
                  <div className="details">{describeRoom(room)}</div>
                </div>
              </li>
            ))}
          </ul>
          <details className="add">
            <summary>Make a new plan</summary>
            <p className="hint">Uses the rooms saved above, and replaces this plan.</p>
            {form}
          </details>
          <div className="actions">
            {confirming ? (
              <>
                <span>Delete this seat plan?</span>
                <button className="danger" onClick={handleDelete}>
                  Delete
                </button>
                <button onClick={() => setConfirming(false)}>Cancel</button>
              </>
            ) : (
              <button onClick={() => setConfirming(true)}>Delete the plan</button>
            )}
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </>
      )}
    </section>
  )
}

const textValues = (settings) =>
  Object.fromEntries(Object.entries(settings).map(([name, value]) => [name, String(value)]))

function describeRoom({ student_count, problems }) {
  if (student_count === 0) return 'Not needed'
  const count = problems.never + problems.avoid
  return [studentText(student_count), count > 0 && `${pairText(count)} with the same paper`]
    .filter(Boolean)
    .join(' · ')
}

function PlanStatus({ plan }) {
  const { never, avoid } = plan.problems
  return (
    <>
      {plan.is_outdated && (
        <div className="notice warning" role="alert">
          <p>
            <strong>This plan is out of date.</strong> Students, papers or rooms have
            changed since it was made. Make a new plan.
          </p>
        </div>
      )}
      {never > 0 && (
        <div className="notice warning">
          <p>
            <strong>{pairText(never)} of neighbours have the same paper</strong> where you
            chose “never”. These rooms don’t have enough different papers or free seats.
            Choose more rooms to keep them apart.
          </p>
        </div>
      )}
      <p className="hint">
        Made on {formatMoment(plan.created_at)}.{' '}
        {avoid > 0
          ? `${pairText(avoid)} have the same paper where you chose “avoid”.`
          : never === 0 && 'It follows all your rules.'}
      </p>
    </>
  )
}
