import { useState } from 'react'
import {
  addEmptyColumn,
  addEmptyRow,
  copyColumn,
  copyRow,
  labelGrid,
  MAX_COLUMNS,
  MAX_ROWS,
  MAX_SEATS,
  paintCell,
  paintColumn,
  paintRow,
  removeColumn,
  removeRow,
  seatText,
} from '../layout.js'

const TOOLS = [
  ...Array.from({ length: MAX_SEATS }, (_, index) => ({
    type: 'seats',
    seats: index + 1,
    label: String(index + 1),
    name: seatText(index + 1),
  })),
  { type: 'gap', label: 'Gap', name: 'Gap or aisle' },
  { type: 'broken', label: 'Broken', name: 'Broken bench' },
]

const ROW_ACTIONS = {
  paint: paintRow,
  copy: copyRow,
  addEmpty: addEmptyRow,
  remove: removeRow,
}
const COLUMN_ACTIONS = {
  paint: paintColumn,
  copy: copyColumn,
  addEmpty: addEmptyColumn,
  remove: removeColumn,
}

function describeCell(cell, label, r, c) {
  if (!cell) return `Gap, row ${r + 1}, column ${c + 1}`
  return `Bench ${label}, ${seatText(cell.seats)}${cell.is_broken ? ', broken' : ''}`
}

// Choose a tool, then tap benches to paint them. Tapping a row or column
// heading selects all of it.
export default function LayoutGrid({ grid, onChange }) {
  const [tool, setTool] = useState(TOOLS[1])
  const [selected, setSelection] = useState(null) // { isRow, index }

  const labels = labelGrid(grid)
  const columnCount = grid[0].length
  // Undo can remove the selected row or column, so check that it still exists.
  const isValid = selected && selected.index < (selected.isRow ? grid.length : columnCount)
  const selection = isValid ? selected : null
  const isSelected = (isRow, index) =>
    selection?.isRow === isRow && selection.index === index

  function toggleSelection(isRow, index) {
    setSelection(isSelected(isRow, index) ? null : { isRow, index })
  }

  function handleAction(name) {
    const actions = selection.isRow ? ROW_ACTIONS : COLUMN_ACTIONS
    onChange(actions[name](grid, selection.index, tool))
    setSelection(null)
  }

  return (
    <>
      <div className="tools" role="group" aria-label="Tool">
        <span className="tools-label">Seats</span>
        {TOOLS.map((option) => (
          <button
            key={option.label}
            aria-label={option.name}
            aria-pressed={option === tool}
            onClick={() => setTool(option)}
          >
            {option.label}
          </button>
        ))}
      </div>

      {selection ? (
        <SelectionActions
          selection={selection}
          toolName={tool.name}
          isFull={selection.isRow ? grid.length >= MAX_ROWS : columnCount >= MAX_COLUMNS}
          onAction={handleAction}
          onCancel={() => setSelection(null)}
        />
      ) : (
        <p className="hint">
          Tap a bench to paint it: {tool.name.toLowerCase()}. Tap a ▸ or ▾ heading for a
          whole row or column.
        </p>
      )}

      <div className="grid-scroll">
        <table className="bench-grid">
          <caption>Front of the room</caption>
          <thead>
            <tr>
              <td />
              {grid[0].map((_, c) => (
                <th key={c} scope="col">
                  <button
                    aria-label={`Column ${c + 1}`}
                    aria-pressed={isSelected(false, c)}
                    onClick={() => toggleSelection(false, c)}
                  >
                    ▾
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {grid.map((row, r) => (
              <tr key={r}>
                <th scope="row">
                  <button
                    aria-label={`Row ${r + 1}`}
                    aria-pressed={isSelected(true, r)}
                    onClick={() => toggleSelection(true, r)}
                  >
                    {labels[r].letter ?? '–'} ▸
                  </button>
                </th>
                {row.map((cell, c) => (
                  <td
                    key={c}
                    className={
                      isSelected(true, r) || isSelected(false, c) ? 'selected' : undefined
                    }
                  >
                    <Bench
                      cell={cell}
                      label={labels[r].cells[c]}
                      description={describeCell(cell, labels[r].cells[c], r, c)}
                      onClick={() => onChange(paintCell(grid, r, c, tool))}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function Bench({ cell, label, description, onClick }) {
  const kind = !cell ? 'gap' : cell.is_broken ? 'broken' : ''
  return (
    <button className={`bench ${kind}`} aria-label={description} onClick={onClick}>
      {cell && <small>{label}</small>}
      {cell && (cell.is_broken ? '✕' : cell.seats)}
    </button>
  )
}

function SelectionActions({ selection, toolName, isFull, onAction, onCancel }) {
  const what = selection.isRow ? 'row' : 'column'
  return (
    <div className="notice">
      <p>
        {selection.isRow ? 'Row' : 'Column'} {selection.index + 1}
      </p>
      <div className="actions">
        <button onClick={() => onAction('paint')}>Paint: {toolName.toLowerCase()}</button>
        <button disabled={isFull} onClick={() => onAction('copy')}>
          Copy
        </button>
        <button disabled={isFull} onClick={() => onAction('addEmpty')}>
          Add empty {what} after
        </button>
        <button onClick={() => onAction('remove')}>Remove</button>
        <button onClick={onCancel}>Cancel</button>
      </div>
    </div>
  )
}
