import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import {
  deletePlan,
  getExamDay,
  getPlan,
  makePlan,
  publishPlan,
  saveDayRooms,
  unpublishPlan,
  updatePlan,
} from '../api.js'
import CheckboxList from '../components/CheckboxList.jsx'
import ClashWarning from '../components/ClashWarning.jsx'
import PlanSection from '../components/PlanSection.jsx'
import { formatDate } from '../dates.js'
import { seatText } from '../layout.js'
import { countDay, studentText } from '../routine.js'

// One date of an exam: how many students it has, its rooms and its seat plan.
export default function ExamDay() {
  const { dayId } = useParams()
  const [data, setData] = useState(null) // { day, plan }
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    const [day, plan] = await Promise.all([getExamDay(dayId), getPlan(dayId)])
    return { day, plan }
  }, [dayId])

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

  // Make a change, then load everything again.
  async function save(change) {
    await change()
    setData(await load())
  }

  if (error) {
    return (
      <p className="error" role="alert">
        {error} <Link to="/exams">All exams</Link>
      </p>
    )
  }
  if (!data) return <p>Loading…</p>

  const { day, plan } = data

  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        <Link to="/exams">All exams</Link>
        <Link to={`/exams/${day.exam_id}`}>{day.exam_name}</Link>
        <span aria-current="page">{formatDate(day.held_on)}</span>
      </nav>
      <h2>Rooms</h2>
      <ClashWarning clashes={day.clashes} />
      <RoomsForm
        day={day}
        isLocked={Boolean(plan?.published_at)}
        onSave={(roomIds) => save(() => saveDayRooms(day.id, roomIds))}
      />
      <PlanSection
        day={day}
        plan={plan}
        actions={{
          make: (settings) => save(() => makePlan(day.id, settings)),
          update: () => save(() => updatePlan(day.id, plan.version)),
          publish: () => save(() => publishPlan(day.id, plan.version)),
          unpublish: () => save(() => unpublishPlan(day.id)),
          remove: () => save(() => deletePlan(day.id)),
        }}
      />
    </>
  )
}

function RoomsForm({ day, isLocked, onSave }) {
  const savedIds = day.rooms.filter((room) => room.is_chosen).map(({ id }) => id)
  const [chosenIds, setChosenIds] = useState(savedIds)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [saving, setSaving] = useState(false)

  const students = countDay(day)
  const seats = day.rooms
    .filter((room) => chosenIds.includes(room.id))
    .reduce((total, room) => total + room.seat_count, 0)
  const hasChanges =
    chosenIds.length !== savedIds.length || chosenIds.some((id) => !savedIds.includes(id))

  const options = day.rooms
    .map((room) => {
      const state =
        (room.used_by && `used by ${room.used_by}`) ||
        (room.seat_count === 0 && 'no usable benches yet') ||
        seatText(room.seat_count)
      return {
        value: room.id,
        label: `${room.building_code} ${room.name}, ${state}`,
        // A chosen room can always be removed, even if its benches are gone.
        disabled:
          !chosenIds.includes(room.id) && (Boolean(room.used_by) || room.seat_count === 0),
      }
    })
    // "numeric" puts room 9 before room 10.
    .sort((a, b) => a.label.localeCompare(b.label, undefined, { numeric: true }))

  function handleChange(ids) {
    setChosenIds(ids)
    setNotice('')
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await onSave(chosenIds)
      setNotice('Saved.')
    } catch (problem) {
      setError(problem.message)
    }
    setSaving(false)
  }

  if (options.length === 0) {
    return (
      <p className="hint">
        There are no rooms yet. Add them under <Link to="/buildings">Buildings</Link>.
      </p>
    )
  }
  return (
    <form onSubmit={handleSubmit}>
      <fieldset className="plain item-form" disabled={saving || isLocked}>
        <CheckboxList
          label="Rooms"
          options={options}
          value={chosenIds}
          onChange={handleChange}
        />
      </fieldset>
      <div className="save-bar">
        <p>
          <strong>{studentText(students)}</strong>, {seatText(seats)}
          <br />
          <span className={seats < students ? 'error' : 'hint'}>
            {seats < students
              ? `${seatText(students - seats)} missing`
              : `${seatText(seats - students)} to spare`}
          </span>
        </p>
        <button className="primary" disabled={saving || !hasChanges}>
          Save
        </button>
      </div>
      {isLocked && (
        <p className="hint">The seat plan is published. Unpublish it to change rooms.</p>
      )}
      {notice && !hasChanges && <p role="status">{notice}</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}
