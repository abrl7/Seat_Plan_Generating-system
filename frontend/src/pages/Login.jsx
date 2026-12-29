import { logIn } from '../api.js'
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

export default function Login({ onLogin }) {
  return (
    <main className="narrow">
      <h1>Exam Seat Plan Generator</h1>
      <h2>Admin login</h2>
      <ItemForm
        fields={FIELDS}
        submitLabel="Log in"
        onSubmit={async (values) => onLogin(await logIn(values))}
      />
    </main>
  )
}
