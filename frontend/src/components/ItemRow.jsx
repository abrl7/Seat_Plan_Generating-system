import { useState } from 'react'
import { Link } from 'react-router'
import ItemForm from './ItemForm.jsx'

// Children, if any, are shown below the item.
export default function ItemRow({
  level,
  item,
  canEdit,
  linkTo,
  onUpdate,
  onDelete,
  children,
}) {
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
          fields={level.editFields ?? level.fields}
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
      <div className="open">
        {linkTo ? <Link to={linkTo(item)}>{description}</Link> : description}
        {level.details && <div className="details">{level.details(item)}</div>}
      </div>
      {canEdit && (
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
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {children && <div className="children">{children}</div>}
    </li>
  )
}
