import { useEffect, useState } from 'react'
import { getLayout, saveLayout } from '../api.js'
import {
  benchesFromGrid,
  benchText,
  countGrid,
  gridFromBenches,
  isSameLayout,
  seatText,
} from '../layout.js'
import { readDraft, writeDraft } from '../layoutDraft.js'
import { useUser } from '../useUser.js'
import LayoutGrid from './LayoutGrid.jsx'
import LayoutStart from './LayoutStart.jsx'

const UNDO_STEPS = 50

// Decide what to show first: the saved layout, or an unsaved draft of it.
function openLayout(layout, draft) {
  const savedGrid = gridFromBenches(layout.benches)
  const draftGrid = draft && gridFromBenches(draft.benches)
  if (!draftGrid || isSameLayout(draftGrid, savedGrid)) {
    return { history: [savedGrid], baseVersion: layout.version, notice: '' }
  }
  return {
    history: [savedGrid, draftGrid],
    baseVersion: draft.version,
    notice: 'Your unsaved changes from last time are back.',
  }
}

export default function LayoutEditor({ room, initialLayout }) {
  const user = useUser()
  const [opened] = useState(() =>
    openLayout(initialLayout, readDraft(user.id, room.id)),
  )

  const [saved, setSaved] = useState(initialLayout) // the newest layout we know of
  const [baseVersion, setBaseVersion] = useState(opened.baseVersion) // what we edit
  const [history, setHistory] = useState(opened.history) // for Undo; the last is shown
  const [notice, setNotice] = useState(opened.notice)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const grid = history.at(-1)
  const savedGrid = gridFromBenches(saved.benches)
  const hasChanges = !isSameLayout(grid, savedGrid)
  // Someone saved this room after we started from an older version.
  const hasConflict = baseVersion !== saved.version
  const counts = countGrid(grid)

  useEffect(() => {
    const draft = { version: baseVersion, benches: benchesFromGrid(grid) }
    writeDraft(user.id, room.id, hasChanges ? draft : null)
  }, [user.id, room.id, baseVersion, grid, hasChanges])

  function change(nextGrid) {
    setHistory([...history.slice(1 - UNDO_STEPS), nextGrid])
    setNotice('')
    setError('')
  }

  // Forget our changes and show the newest saved layout.
  function showSaved(layout) {
    setSaved(layout)
    setBaseVersion(layout.version)
    setHistory([gridFromBenches(layout.benches)])
    setNotice('')
    setError('')
  }

  async function handleSave() {
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const benches = benchesFromGrid(grid)
      const result = await saveLayout(room.id, { version: baseVersion, benches })
      setSaved(result)
      setBaseVersion(result.version)
      setNotice('Saved.')
    } catch (problem) {
      if (problem.status === 409) await handleOutdated()
      else setError(`${problem.message} Your changes are kept on this device.`)
    }
    setSaving(false)
  }

  async function handleOutdated() {
    try {
      const newest = await getLayout(room.id)
      setSaved(newest)
      // Our own save may have worked while its answer got lost on a bad
      // connection. Then the newest layout is already ours.
      if (isSameLayout(gridFromBenches(newest.benches), grid)) {
        setBaseVersion(newest.version)
        setNotice('Saved.')
      }
    } catch (problem) {
      setError(problem.message)
    }
  }

  return (
    <section>
      <h2>Bench layout</h2>

      {hasConflict && (
        <div className="notice warning" role="alert">
          <p>
            Someone else changed this room after you started. Their layout has{' '}
            {seatText(countGrid(savedGrid).seats)}, and yours has {counts.seats}.
          </p>
          <div className="actions">
            <button onClick={() => showSaved(saved)}>Use theirs</button>
            <button onClick={() => setBaseVersion(saved.version)}>
              Keep mine to replace theirs
            </button>
          </div>
        </div>
      )}
      {notice && (
        <div className="notice" role="status">
          <p>{notice}</p>
        </div>
      )}

      {/* While saving, a disabled fieldset turns off every control inside it. */}
      <fieldset className="plain" disabled={saving}>
        {grid.length === 0 ? (
          <LayoutStart roomId={room.id} onStart={change} />
        ) : (
          <LayoutGrid grid={grid} onChange={change} />
        )}

        <div className="actions below-grid">
          {grid.length > 0 && <button onClick={() => change([])}>Start again</button>}
          {hasChanges && !hasConflict && (
            <button onClick={() => showSaved(saved)}>Discard changes</button>
          )}
        </div>

        <div className="save-bar">
          <p>
            <strong>{seatText(counts.seats)}</strong> on {benchText(counts.benches)}
            {counts.broken > 0 && `, ${counts.broken} broken`}
            <br />
            <span className="hint">
              {hasChanges ? 'Unsaved changes' : 'No unsaved changes'}
            </span>
          </p>
          <div className="actions">
            <button
              disabled={history.length < 2}
              onClick={() => setHistory(history.slice(0, -1))}
            >
              Undo
            </button>
            <button
              className="primary"
              disabled={!hasChanges || hasConflict}
              onClick={handleSave}
            >
              {saving ? 'Saving…' : 'Save'}
            </button>
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </div>
      </fieldset>
    </section>
  )
}
