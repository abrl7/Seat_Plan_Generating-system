import { Link } from 'react-router'
import { showPart } from '../showPart.js'
import { stepsOfDay } from '../steps.js'

// What is done for a date, and what comes next. A step you can already work on opens
// its page, or its part of this page.
export default function PlanSteps({ day, plan, emails }) {
  const pages = {
    papers: `/exams/${day.exam_id}`,
    emails: plan?.published_at && `/exams/days/${day.id}/emails`,
  }
  const parts = { rooms: 'rooms', plan: 'plan' }

  function name({ key, label }) {
    if (pages[key]) return <Link to={pages[key]}>{label}</Link>
    if (parts[key]) {
      return (
        <button className="link" onClick={() => showPart(parts[key])}>
          {label}
        </button>
      )
    }
    return <span>{label}</span>
  }

  return (
    <ol className="steps">
      {stepsOfDay(day, plan, emails).map((step) => (
        <li
          key={step.key}
          className={step.state}
          aria-current={step.state === 'next' ? 'step' : undefined}
        >
          {name(step)}
          {step.state === 'done' && (
            <span className="tick" role="img" aria-label="Done">
              ✓
            </span>
          )}
          <span className={step.isProblem ? 'details error' : 'details'}>{step.detail}</span>
        </li>
      ))}
    </ol>
  )
}
