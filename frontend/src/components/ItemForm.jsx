import { useState } from 'react'
import CheckboxList from './CheckboxList.jsx'

// The form behind every page. Without initial values it adds, with them it edits.
// A field can have options, which makes it a dropdown, and showIf, which hides
// it depending on the other values. Hidden fields are not submitted. Every field
// must be filled in, unless it is marked optional.
export default function ItemForm({ fields, initial, submitLabel, onSubmit, onCancel }) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(
      fields.map(({ name, type }) => [
        name,
        initial?.[name] ?? (type === 'checkboxes' ? [] : ''),
      ]),
    ),
  )
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const isVisible = ({ showIf }) => !showIf || showIf(values)

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      // The parent removes or resets this form once the save has worked.
      await onSubmit(
        Object.fromEntries(
          fields.filter(isVisible).map(({ name }) => [name, values[name]]),
        ),
      )
    } catch (problem) {
      setError(problem.message)
      setSaving(false)
    }
  }

  return (
    <form className="item-form" onSubmit={handleSubmit}>
      {fields.filter(isVisible).map((field) =>
        field.type === 'checkboxes' ? (
          <CheckboxList
            key={field.name}
            label={field.label}
            options={field.options}
            value={values[field.name]}
            onChange={(value) => setValues({ ...values, [field.name]: value })}
          />
        ) : (
          <label key={field.name}>
            {field.label}
            <FieldInput
              field={field}
              value={values[field.name]}
              onChange={(event) =>
                setValues({ ...values, [field.name]: event.target.value })
              }
            />
          </label>
        ),
      )}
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

function FieldInput({ field, value, onChange }) {
  if (field.options) {
    return (
      <select required value={value} onChange={onChange}>
        <option value="">Choose…</option>
        {field.options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    )
  }
  return (
    <input
      required={!field.optional}
      value={value}
      onChange={onChange}
      type={field.type}
      placeholder={field.placeholder}
      autoComplete={field.autoComplete}
      title={field.title}
      pattern={field.pattern}
      minLength={field.minLength}
      maxLength={field.maxLength}
      min={field.min}
      max={field.max}
    />
  )
}
