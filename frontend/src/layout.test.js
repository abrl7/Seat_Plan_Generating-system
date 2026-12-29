import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  addEmptyColumn,
  addEmptyRow,
  benchesFromGrid,
  copyColumn,
  copyRow,
  countGrid,
  fillGrid,
  gridFromBenches,
  isSameLayout,
  labelGrid,
  paintCell,
  paintColumn,
  paintRow,
  removeColumn,
  removeRow,
} from './layout.js'

const GAP = { type: 'gap' }
const BROKEN = { type: 'broken' }
const seats = (count) => ({ type: 'seats', seats: count })

// Short form: a number is a bench, 0 is a gap, and a minus means broken.
const grid = (...rows) =>
  rows.map((row) =>
    row.map((n) => (n === 0 ? null : { seats: Math.abs(n), is_broken: n < 0 })),
  )

test('converts to benches and back without losing gaps', () => {
  const mixed = grid([3, 2, 0, 3], [0, 0, 0, 0], [1, 0, 0, -6])
  assert.equal(benchesFromGrid(mixed).length, 5)
  assert.deepEqual(gridFromBenches(benchesFromGrid(mixed)), mixed)
  assert.deepEqual(gridFromBenches([]), [])
})

test('painting changes one cell and leaves the original alone', () => {
  const before = fillGrid(2, 2, 3)
  const after = paintCell(before, 0, 1, seats(1))
  assert.deepEqual(after, grid([3, 1], [3, 3]))
  assert.deepEqual(before, grid([3, 3], [3, 3]))
})

test('the broken tool switches on and off, and ignores gaps', () => {
  const broken = paintCell(grid([2, 0]), 0, 0, BROKEN)
  assert.deepEqual(broken, grid([-2, 0]))
  assert.deepEqual(paintCell(broken, 0, 0, BROKEN), grid([2, 0]))
  assert.deepEqual(paintCell(broken, 0, 1, BROKEN), broken)
})

test('row and column actions', () => {
  const start = grid([1, 2], [3, 4])
  assert.deepEqual(paintRow(start, 0, seats(6)), grid([6, 6], [3, 4]))
  assert.deepEqual(copyRow(start, 0), grid([1, 2], [1, 2], [3, 4]))
  assert.deepEqual(addEmptyRow(start, 1), grid([1, 2], [3, 4], [0, 0]))
  assert.deepEqual(removeRow(start, 0), grid([3, 4]))
  assert.deepEqual(paintColumn(start, 1, GAP), grid([1, 0], [3, 0]))
  assert.deepEqual(copyColumn(start, 0), grid([1, 1, 2], [3, 3, 4]))
  assert.deepEqual(addEmptyColumn(start, 0), grid([1, 0, 2], [3, 0, 4]))
  assert.deepEqual(removeColumn(start, 1), grid([1], [3]))
})

test('removing the last row or column leaves an empty grid', () => {
  assert.deepEqual(removeRow(grid([1, 2]), 0), [])
  assert.deepEqual(removeColumn(grid([1], [2]), 0), [])
})

test('labels skip gaps and empty rows', () => {
  const labels = labelGrid(grid([3, 0, 2], [0, 0, 0], [0, -1, 1]))
  assert.deepEqual(
    labels.map((row) => row.cells),
    [['A1', null, 'A2'], [null, null, null], [null, 'B1', 'B2']],
  )
  assert.equal(labelGrid(fillGrid(27, 1, 1))[26].letter, 'AA')
})

test('broken benches do not count as seats', () => {
  assert.deepEqual(countGrid(grid([3, 2, 0], [-3, 1, 0])), {
    benches: 3,
    seats: 6,
    broken: 1,
  })
})

test('empty rows and columns at the end make no difference', () => {
  assert.ok(isSameLayout(grid([1]), grid([1, 0], [0, 0])))
  assert.ok(!isSameLayout(grid([1]), grid([2])))
})
