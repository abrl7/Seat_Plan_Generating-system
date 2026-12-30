import { useState } from 'react'
import { logIn, logInToDemo } from '../api.js'
import ItemForm from '../components/ItemForm.jsx'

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

export default function Login({ isDemo, onLogin }) {
  return (
    <main className="narrow">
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
    <div className="notice">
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
