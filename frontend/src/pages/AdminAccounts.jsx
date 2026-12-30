import { useEffect, useState } from 'react'
import { createItem, listItems, resetPassword, updateItem } from '../api.js'
import ItemForm from '../components/ItemForm.jsx'
import PageHeader from '../components/PageHeader.jsx'
import { PASSWORD_LIMITS } from '../passwordRules.js'
import { useUser } from '../useUser.js'

const ROLES = [
  { value: 'faculty_admin', label: 'Faculty admin' },
  { value: 'super_admin', label: 'Super admin' },
]

const TEMPORARY_PASSWORD = {
  name: 'temporary_password',
  label: 'Temporary password (at least 10 characters)',
  type: 'text',
  autoComplete: 'off',
  ...PASSWORD_LIMITS,
}

function accountFields(faculties) {
  return [
    { name: 'full_name', label: 'Full name', type: 'text', maxLength: 120 },
    { name: 'email', label: 'Email', type: 'email', maxLength: 254 },
    { name: 'role', label: 'Role', options: ROLES },
    {
      name: 'faculty_id',
      label: 'Faculty',
      options: faculties.map(({ id, name }) => ({ value: id, label: name })),
      showIf: (values) => values.role === 'faculty_admin',
    },
  ]
}

const loadPage = () => Promise.all([listItems('users'), listItems('faculties')])

export default function AdminAccounts({ onOwnAccountChanged }) {
  const [data, setData] = useState(null) // [admins, faculties]
  const [error, setError] = useState('')
  const [addCount, setAddCount] = useState(0)

  useEffect(() => {
    let ignore = false
    loadPage().then(
      (result) => !ignore && setData(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [])

  // Make a change, then load the page's data again.
  async function save(change) {
    await change()
    setData(await loadPage())
  }

  if (error) {
    return (
      <p className="error" role="alert">
        {error}
      </p>
    )
  }
  if (!data) return <p>Loading…</p>

  const [admins, faculties] = data
  const fields = accountFields(faculties)

  return (
    <section>
      <PageHeader title="Admins" />
      <ul className="items">
        {admins.map((admin) => (
          <AdminRow
            key={admin.id}
            admin={admin}
            facultyName={faculties.find(({ id }) => id === admin.faculty_id)?.name}
            fields={fields}
            save={save}
            onOwnAccountChanged={onOwnAccountChanged}
          />
        ))}
      </ul>

      <h2>Add an admin</h2>
      <p className="hint">
        Give them the temporary password yourself. They must change it when they first log
        in.
      </p>
      <ItemForm
        key={addCount}
        fields={[...fields, TEMPORARY_PASSWORD]}
        submitLabel="Add"
        onSubmit={async (values) => {
          await save(() => createItem('users', values))
          setAddCount((count) => count + 1)
        }}
      />
    </section>
  )
}

function AdminRow({ admin, facultyName, fields, save, onOwnAccountChanged }) {
  const [mode, setMode] = useState('view') // 'view', 'edit' or 'reset'
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const isYou = useUser().id === admin.id

  function changeMode(next) {
    setMessage('')
    setError('')
    setMode(next)
  }

  async function handleEdit(values) {
    await save(async () => {
      const updated = await updateItem('users', admin.id, values)
      if (isYou) onOwnAccountChanged(updated)
    })
    changeMode('view')
  }

  async function handleReset({ temporary_password }) {
    await save(() => resetPassword(admin.id, temporary_password))
    changeMode('view')
    setMessage('Password reset. Give them the temporary password.')
  }

  async function toggleActive() {
    changeMode('view')
    try {
      await save(() => updateItem('users', admin.id, { is_active: !admin.is_active }))
    } catch (problem) {
      setError(problem.message)
    }
  }

  if (mode !== 'view') {
    const isEdit = mode === 'edit'
    return (
      <li>
        <ItemForm
          fields={isEdit ? fields : [TEMPORARY_PASSWORD]}
          initial={isEdit ? admin : undefined}
          submitLabel={isEdit ? 'Save' : 'Reset password'}
          onSubmit={isEdit ? handleEdit : handleReset}
          onCancel={() => changeMode('view')}
        />
      </li>
    )
  }

  return (
    <li className={admin.is_active ? undefined : 'inactive'}>
      <span>
        <strong>{admin.full_name}</strong>
        {isYou && ' (you)'}
        {!admin.is_active && ' (deactivated)'}
        <br />
        {admin.email}
        <br />
        {facultyName ? `Admin of ${facultyName}` : 'Super admin'}
      </span>
      <div className="actions">
        <button onClick={() => changeMode('edit')}>Edit</button>
        {/* Your own password has its own page, and you can't lock yourself out here. */}
        {!isYou && (
          <>
            <button onClick={() => changeMode('reset')}>Reset password</button>
            <button onClick={toggleActive}>
              {admin.is_active ? 'Deactivate' : 'Activate'}
            </button>
          </>
        )}
      </div>
      {message && <p role="status">{message}</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </li>
  )
}
