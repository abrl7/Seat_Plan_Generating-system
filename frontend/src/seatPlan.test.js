import assert from 'node:assert/strict'
import { test } from 'node:test'
import { neighbourRooms, seatGrid, styleOfPapers } from './seatPlan.js'

test('students are placed on their bench and seat', () => {
  const benches = [
    { row_number: 1, column_number: 1, seats: 2, is_broken: false },
    { row_number: 1, column_number: 3, seats: 1, is_broken: true },
  ]
  const student = { row_number: 1, column_number: 1, seat_number: 2, roll_number: 'R1' }
  assert.deepEqual(seatGrid(benches, [student]), [
    [
      { label: 'A1', is_broken: false, students: [null, student] },
      null,
      { label: 'A2', is_broken: true, students: [null] },
    ],
  ])
})

test('every paper has its own letter, even when colors repeat', () => {
  const papers = Array.from({ length: 30 }, (_, id) => ({ id }))
  const styles = styleOfPapers(papers)
  assert.deepEqual(styles.get(9), { letter: 'J', color: 'paper-1' })
  assert.equal(new Set([...styles.values()].map(({ letter }) => letter)).size, 30)
})

test('empty rooms are skipped on the way to the next room', () => {
  const rooms = [
    { id: 5, is_empty: false },
    { id: 3, is_empty: true },
    { id: 9, is_empty: false },
    { id: 1, is_empty: true },
  ]
  const ids = (id) => {
    const { previous, next } = neighbourRooms(rooms, id)
    return [previous?.id, next?.id]
  }
  assert.deepEqual(ids(5), [undefined, 9])
  assert.deepEqual(ids(3), [5, 9])
  assert.deepEqual(ids(9), [5, undefined])
})
