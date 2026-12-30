import { useState } from 'react'
import { logIn, logInToDemo } from '../api.js'
import ItemForm from '../components/ItemForm.jsx'
import RoomMap from '../components/RoomMap.jsx'
import { styleOfPapers } from '../seatPlan.js'
import { usePageTitle } from '../usePageTitle.js'

const FIELDS = [
  { name: 'email', label: 'Email', type: 'email', autoComplete: 'username' },
  {
    name: 'password',
    label: 'Password',
    type: 'password',
    maxLength: 128,
    autoComplete: 'current-password',
  },
]

// A made-up room as decoration: 7 rows with an aisle, and neighbours with other papers.
const STYLES = styleOfPapers([{ id: 0 }, { id: 1 }, { id: 2 }])
const BENCHES = [1, 2, 3, 4, 5, 6, 7].flatMap((row_number) =>
  [1, 2, 4].map((column_number) => ({
    row_number,
    column_number,
    seats: 3,
    is_broken: false,
  })),
)
const SEATS = BENCHES.flatMap(({ row_number, column_number }) =>
  [1, 2, 3].map((seat_number) => ({
    row_number,
    column_number,
    seat_number,
    paper_id: (row_number + seat_number) % 3,
  })),
)

export default function Login({ isDemo, onLogin }) {
  usePageTitle('')
  return (
    <main className="login">
      <div className="login-room">
        <RoomMap benches={BENCHES} seats={SEATS} styles={STYLES} />
      </div>
      <div className="narrow">
        <h1>Exam Seat Plan Generator</h1>
        {isDemo ? (
          <DemoLogin onLogin={onLogin} />
        ) : (
          <>
            <h2>Admin login</h2>
            <ItemForm
              fields={FIELDS}
              submitLabel="Log in"
              onSubmit={async (values) => onLogin(await logIn(values))}
            />
          </>
        )}
      </div>
    </main>
  )
}

function DemoLogin({ onLogin }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleClick() {
    setBusy(true)
    setError('')
    try {
      onLogin(await logInToDemo())
    } catch (problem) {
      setError(problem.message)
      setBusy(false)
    }
  }

  return (
    <div>
      <p>
        Look around with about 2,000 made-up students. You are the admin of a faculty: make
        a seat plan, move students, publish and print it.
      </p>
      <div className="actions">
        <button className="primary" disabled={busy} onClick={handleClick}>
          {busy ? 'Opening the demo…' : 'Try the demo'}
        </button>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
