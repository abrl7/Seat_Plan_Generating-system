import { useState } from 'react'

// Used both for adding (no initial values) and for editing.
export default function ItemForm({ fields, initial, submitLabel, onSubmit, onCancel }) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(fields.map(({ name }) => [name, initial?.[name] ?? ''])),
  )
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      // The parent removes or resets this form once the save has worked.
      await onSubmit(values)
    } catch (problem) {
      setError(problem.message)
      setSaving(false)
    }
  }

  return (
    <form className="item-form" onSubmit={handleSubmit}>
      {fields.map(({ name, label, ...inputProps }) => (
        <label key={name}>
          {label}
          <input
            {...inputProps}
            required
            value={values[name]}
            onChange={(event) => setValues({ ...values, [name]: event.target.value })}
          />
        </label>
      ))}
      <div className="actions">
        <button type="submit" className="primary" disabled={saving}>
          {submitLabel}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}
