import assert from 'node:assert/strict'
import { test } from 'node:test'
import { statusOfDay } from './routine.js'

const day = {
  clashes: [],
  papers: [{ batches: [{ student_count: 40 }], resit_count: 2 }],
  room_count: 1,
  seat_count: 42,
  plan_status: null,
}
const text = (changes) => statusOfDay({ ...day, ...changes }).text

test('the list of dates says what each date needs', () => {
  assert.equal(text({ papers: [], room_count: 0, seat_count: 0 }), 'Next: add papers')
  assert.equal(text({ room_count: 0, seat_count: 0 }), 'Next: choose rooms')
  assert.equal(text({ seat_count: 41 }), 'Next: choose rooms')
  assert.equal(text({}), 'Next: make the seat plan')
  assert.equal(text({ clashes: [{}], plan_status: 'draft' }), 'Next: solve the clashes')
  assert.equal(text({ plan_status: 'draft' }), 'Draft seat plan')
  assert.deepEqual(statusOfDay({ ...day, plan_status: 'published' }), {
    text: 'Published',
    isDone: true,
  })
})
