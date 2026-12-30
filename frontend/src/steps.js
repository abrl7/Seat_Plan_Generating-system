// The way from an empty exam date to informed students. Plain functions, so they can
// be tested without a browser.

import { seatText } from './layout.js'
import { countDay, studentText } from './routine.js'

const countText = (count, one, many) => (count === 1 ? `1 ${one}` : `${count} ${many}`)

function papersStep({ papers, clashes }) {
  if (papers.length === 0) return { detail: 'None yet' }
  if (clashes.length > 0) {
    return { detail: `${studentText(clashes.length)} with two`, isProblem: true }
  }
  return { detail: countText(papers.length, 'paper', 'papers'), isDone: true }
}

function roomsStep(day) {
  const chosen = day.rooms.filter((room) => room.is_chosen)
  if (chosen.length === 0) return { detail: 'None yet' }
  const seats = chosen.reduce((total, room) => total + room.seat_count, 0)
  const missing = countDay(day) - seats
  if (missing > 0) return { detail: `${seatText(missing)} missing`, isProblem: true }
  return { detail: seatText(seats), isDone: true }
}

function planStep(plan) {
  if (!plan) return { detail: 'Not made yet' }
  if (plan.is_outdated) return { detail: 'Out of date', isProblem: true }
  const seated = plan.rooms.reduce((total, room) => total + room.student_count, 0)
  return { detail: `${seated} seated`, isDone: true }
}

function emailStep(emails) {
  if (!emails) return { detail: 'After publishing' }
  const missing = emails.to_send + emails.failed.length
  if (missing > 0) {
    return emails.has_started
      ? { detail: `${missing} not sent`, isProblem: true }
      : { detail: `${missing} to send` }
  }
  if (emails.waiting > 0) return { detail: `Sending ${emails.waiting}` }
  return { detail: `${emails.sent} sent`, isDone: true }
}

// emails is null until the plan is published. The first step that isn't done is the
// next one, even if later steps were done before something changed.
export function stepsOfDay(day, plan, emails) {
  const steps = [
    { key: 'papers', label: 'Papers', ...papersStep(day) },
    { key: 'rooms', label: 'Rooms', ...roomsStep(day) },
    { key: 'plan', label: 'Seat plan', ...planStep(plan) },
    {
      key: 'publish',
      label: 'Published',
      detail: plan?.published_at ? 'Yes' : 'Not yet',
      isDone: Boolean(plan?.published_at),
    },
    { key: 'emails', label: 'Emails', ...emailStep(emails) },
  ]
  const next = steps.find((step) => !step.isDone)
  return steps.map((step) => ({
    key: step.key,
    label: step.label,
    detail: step.detail,
    isProblem: Boolean(step.isProblem),
    state: step.isDone ? 'done' : step === next ? 'next' : 'later',
  }))
}

// What to do now, as { key, title, text }. Null if there is nothing to press here: an
// out-of-date plan has its own warning, and emails may be on their way or too late.
export function nextAction(day, plan, emails) {
  const next = stepsOfDay(day, plan, emails).find(({ state }) => state === 'next')
  if (!next) {
    return { key: 'ready', title: 'This date is ready', text: 'The students know their seats.' }
  }
  switch (next.key) {
    case 'papers':
      return day.clashes.length > 0
        ? {
            key: 'papers',
            title: 'Next: solve the clashes',
            text: 'A student can sit only one paper on a date.',
          }
        : {
            key: 'papers',
            title: 'Next: add the papers',
            text: 'Say which batches sit an exam on this date.',
          }
    case 'rooms':
      return {
        key: 'rooms',
        title: next.isProblem ? 'Next: choose more rooms' : 'Next: choose the rooms',
        text: `You need seats for ${studentText(countDay(day))}.`,
      }
    case 'plan':
      return plan
        ? null
        : {
            key: 'plan',
            title: 'Next: make the seat plan',
            text: 'Choose the rules, or keep the usual ones.',
          }
    case 'publish':
      return {
        key: 'publish',
        title: 'Next: check and publish',
        text: 'Publishing locks the plan, and the papers and rooms of this date. Then you can print it.',
      }
    default:
      return emails && !emails.has_started && emails.to_send + emails.failed.length > 0
        ? {
            key: 'emails',
            title: 'Next: tell the students',
            text: 'Send everyone their room and seat by email.',
          }
        : null
  }
}
