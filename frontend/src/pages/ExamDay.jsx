import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import {
  deletePlan,
  getEmailStatus,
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
import NextStep from '../components/NextStep.jsx'
import PageHeader, { PageError } from '../components/PageHeader.jsx'
import PlanSection from '../components/PlanSection.jsx'
import PlanSteps from '../components/PlanSteps.jsx'
import { formatDate } from '../dates.js'
import { seatText } from '../layout.js'
import { countDay, studentText } from '../routine.js'

// One date of an exam: how many students it has, its rooms and its seat plan.
export default function ExamDay() {
  const { dayId } = useParams()
  const [data, setData] = useState(null) // { day, plan, emails }
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    const [day, plan] = await Promise.all([getExamDay(dayId), getPlan(dayId)])
    // Only a published plan has emails. The page is still useful without their status.
    const emails = plan?.published_at ? await getEmailStatus(dayId).catch(() => null) : null
    return { day, plan, emails }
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

  if (error) return <PageError message={error} to="/exams" label="All exams" />
  if (!data) return <p>Loading…</p>

  const { day, plan, emails } = data
  const roomsForm = (
    <RoomsForm
      day={day}
      isLocked={Boolean(plan?.published_at)}
      onSave={(roomIds) => save(() => saveDayRooms(day.id, roomIds))}
    />
  )

  return (
    <>
      <PageHeader
        title={formatDate(day.held_on)}
        trail={[
          { to: '/exams', label: 'All exams' },
          { to: `/exams/${day.exam_id}`, label: day.exam_name },
        ]}
      />
      <PlanSteps day={day} plan={plan} emails={emails} />
      <ClashWarning clashes={day.clashes} />
      <NextStep
        day={day}
        plan={plan}
        emails={emails}
        onPublish={() => save(() => publishPlan(day.id, plan.version))}
      />
      {!plan && (
        <section>
          <h2 id="rooms" tabIndex={-1}>
            Rooms
          </h2>
          {roomsForm}
        </section>
      )}
      <PlanSection
        day={day}
        plan={plan}
        emails={emails}
        roomsForm={roomsForm}
        actions={{
          // The new plan appears at the top, far above the button.
          make: async (settings) => {
            await save(() => makePlan(day.id, settings))
            window.scrollTo(0, 0)
          },
          update: () => save(() => updatePlan(day.id, plan.version)),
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
