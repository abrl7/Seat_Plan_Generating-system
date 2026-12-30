import { useCallback, useEffect, useState } from 'react'
import { createItem, deleteItem, listItems, updateItem } from '../api.js'
import ItemForm from './ItemForm.jsx'
import ItemRow from './ItemRow.jsx'

// Lists one level, such as the departments of one faculty.
export default function ItemList({ level, showHeading, parentId, canEdit, linkTo }) {
  const [items, setItems] = useState(null) // null means still loading
  const [error, setError] = useState('')
  const [addCount, setAddCount] = useState(0)

  const { path, parentField } = level

  const fetchItems = useCallback(
    () => listItems(path, parentField ? { [parentField]: parentId } : {}),
    [path, parentField, parentId],
  )

  // The first load, when this list appears.
  useEffect(() => {
    let ignore = false
    fetchItems().then(
      (result) => !ignore && setItems(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [fetchItems])

  // After every change we load the list again, so the page always shows what
  // the database really holds.
  async function reload() {
    try {
      setItems(await fetchItems())
      setError('')
    } catch (problem) {
      setError(problem.message)
    }
  }

  async function handleCreate(values) {
    await createItem(path, {
      ...level.newItem, // values that the form doesn't ask for
      ...values,
      ...(parentField && { [parentField]: parentId }),
    })
    await reload()
    setAddCount((count) => count + 1)
  }

  async function handleUpdate(id, changes) {
    await updateItem(path, id, changes)
    await reload()
  }

  async function handleDelete(id) {
    await deleteItem(path, id)
    await reload()
  }

  return (
    <section>
      {showHeading && <h2>{level.plural}</h2>}
      {error && (
        <p className="error" role="alert">
          {error} <button onClick={reload}>Try again</button>
        </p>
      )}
      {!items && !error && <p>Loading…</p>}
      {items?.length === 0 && (
        <p className="hint">
          No {level.plural.toLowerCase()} yet.{canEdit && ' Add the first one below.'}
        </p>
      )}
      {items?.length > 0 && (
        <ul className="items">
          {items.map((item) => (
            <ItemRow
              key={item.id}
              level={level}
              canEdit={canEdit}
              item={item}
              linkTo={linkTo}
              onUpdate={handleUpdate}
              onDelete={handleDelete}
            />
          ))}
        </ul>
      )}

      {canEdit && (
        <>
          <h2>
            Add {/^[aeiou]/.test(level.singular) ? 'an' : 'a'} {level.singular}
          </h2>
          {level.hint && <p className="hint">{level.hint}</p>}
          {/* A new key makes React build a fresh, empty form after each save. */}
          <ItemForm
            key={addCount}
            fields={level.fields}
            submitLabel="Add"
            onSubmit={handleCreate}
          />
        </>
      )}
    </section>
  )
}
