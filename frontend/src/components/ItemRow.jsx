import { useState } from 'react'
import ItemForm from './ItemForm.jsx'

export default function ItemRow({ level, item, onOpen, onUpdate, onDelete }) {
  const [mode, setMode] = useState('view') // 'view', 'edit' or 'delete'
  const [error, setError] = useState('')
  const [deleting, setDeleting] = useState(false)
  const description = level.describe(item)

  function changeMode(next) {
    setError('')
    setMode(next)
  }

  async function handleUpdate(values) {
    await onUpdate(item.id, values)
    changeMode('view')
  }

  async function handleDelete() {
    setDeleting(true)
    try {
      await onDelete(item.id)
    } catch (problem) {
      changeMode('view')
      setError(problem.message)
    }
    setDeleting(false)
  }

  if (mode === 'edit') {
    return (
      <li>
        <ItemForm
          fields={level.fields}
          initial={item}
          submitLabel="Save"
          onSubmit={handleUpdate}
          onCancel={() => changeMode('view')}
        />
      </li>
    )
  }

  if (mode === 'delete') {
    return (
      <li>
        <span>
          Delete {description}? {level.deleteNote}
        </span>
        <div className="actions">
          <button className="danger" onClick={handleDelete} disabled={deleting}>
            Delete
          </button>
          <button onClick={() => changeMode('view')}>Cancel</button>
        </div>
      </li>
    )
  }

  return (
    <li>
      {onOpen ? (
        <button className="open" onClick={() => onOpen(item)}>
          {description}
        </button>
      ) : (
        <span>{description}</span>
      )}
      <div className="actions">
        <button aria-label={`Edit ${description}`} onClick={() => changeMode('edit')}>
          Edit
        </button>
        <button
          aria-label={`Delete ${description}`}
          onClick={() => changeMode('delete')}
        >
          Delete
        </button>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </li>
  )
}
