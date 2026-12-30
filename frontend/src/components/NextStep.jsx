import { Link } from 'react-router'
import { pairText } from '../routine.js'
import { showPart } from '../showPart.js'
import { nextAction } from '../steps.js'
import ConfirmButton from './ConfirmButton.jsx'

// The one thing to do now, with the button that does it or leads to it.
export default function NextStep({ day, plan, emails, onPublish }) {
  const next = nextAction(day, plan, emails)
  if (!next) return null
  const buttons = {
    papers: (
      <Link className="button primary" to={`/exams/${day.exam_id}`}>
        {day.papers.length === 0 ? 'Add papers' : 'Go to the papers'}
      </Link>
    ),
    rooms: (
      <button className="primary" onClick={() => showPart('rooms')}>
        Choose rooms
      </button>
    ),
    plan: (
      <button className="primary" onClick={() => showPart('plan')}>
        Choose the rules
      </button>
    ),
    publish: plan && (
      <ConfirmButton
        label="Publish"
        question={publishQuestion(plan.problems)}
        onConfirm={onPublish}
      />
    ),
    emails: (
      <Link className="button primary" to={`/exams/days/${day.id}/emails`}>
        Email the students
      </Link>
    ),
  }
  return (
    <section className={next.key === 'ready' ? 'next-step ready' : 'next-step'}>
      <div>
        <h2>{next.title}</h2>
        <p>{next.text}</p>
      </div>
      {buttons[next.key]}
    </section>
  )
}

function publishQuestion({ never, avoid }) {
  const count = never + avoid
  return count === 0
    ? 'Publish this plan?'
    : `Publish this plan, although ${pairText(count)} of neighbours ${count === 1 ? 'has' : 'have'} the same paper?`
}
