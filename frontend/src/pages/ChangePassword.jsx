import { useState } from 'react'
import { changePassword } from '../api.js'
import ItemForm from '../components/ItemForm.jsx'
import PageHeader from '../components/PageHeader.jsx'
import { PASSWORD_LIMITS } from '../passwordRules.js'

const FIELDS = [
  {
    name: 'current_password',
    label: 'Current password',
    type: 'password',
    maxLength: 128,
    autoComplete: 'current-password',
  },
  {
    name: 'new_password',
    label: 'New password (at least 10 characters)',
    type: 'password',
    autoComplete: 'new-password',
    ...PASSWORD_LIMITS,
  },
  {
    name: 'repeated',
    label: 'New password again',
    type: 'password',
    autoComplete: 'new-password',
    ...PASSWORD_LIMITS,
  },
]

export default function ChangePassword({ isTemporary, onChanged }) {
  const [savedCount, setSavedCount] = useState(0)

  async function handleSubmit({ repeated, ...passwords }) {
    if (passwords.new_password !== repeated) {
      throw new Error('The new passwords are different.')
    }
    await changePassword(passwords)
    setSavedCount((count) => count + 1)
    onChanged()
  }

  return (
    <section className="narrow">
      <PageHeader title="Change password" />
      {isTemporary && <p>You have a temporary password. Choose your own to continue.</p>}
      {savedCount > 0 && (
        <p role="status">Password changed. Other browsers have been logged out.</p>
      )}
      <ItemForm
        key={savedCount}
        fields={FIELDS}
        submitLabel="Change password"
        onSubmit={handleSubmit}
      />
    </section>
  )
}
