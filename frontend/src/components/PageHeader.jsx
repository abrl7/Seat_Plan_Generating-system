import { Link } from 'react-router'
import { usePageTitle } from '../usePageTitle.js'

// The top of every page. The trail holds the pages above this one, from the top down,
// each as { to, label }. The back button opens the last of them: always one level up,
// not the page you came from, so its label is always true.
export default function PageHeader({ title, trail = [] }) {
  usePageTitle(title)
  const parent = trail.at(-1)
  return (
    <>
      {parent && (
        <div className="page-nav">
          <Link className="button back" to={parent.to}>
            <span aria-hidden="true">‹</span>
            <span className="back-label">
              <span className="sr-only">Back to </span>
              {parent.label}
            </span>
          </Link>
          {/* With one page above, the path would only repeat the button. */}
          {trail.length > 1 && (
            <nav aria-label="Breadcrumb" className="breadcrumb">
              {trail.map(({ to, label }) => (
                <Link key={to} to={to}>
                  {label}
                </Link>
              ))}
              <span aria-current="page">{title}</span>
            </nav>
          )}
        </div>
      )}
      <h1>{title}</h1>
    </>
  )
}

// Shown instead of a page that can't be loaded, with a way out.
export function PageError({ message, to, label }) {
  return (
    <>
      <p className="error" role="alert">
        {message}
      </p>
      <p>
        <Link className="button back" to={to}>
          <span aria-hidden="true">‹</span> {label}
        </Link>
      </p>
    </>
  )
}
