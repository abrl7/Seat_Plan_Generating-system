import assert from 'node:assert/strict'
import { test } from 'node:test'
import { nextAction, stepsOfDay } from './steps.js'

const day = {
  clashes: [],
  papers: [{ batches: [{ student_count: 40 }], resit_count: 2 }],
  rooms: [
    { is_chosen: true, seat_count: 50 },
    { is_chosen: false, seat_count: 30 },
  ],
}
const plan = { is_outdated: false, published_at: null, rooms: [{ student_count: 42 }] }
const published = { ...plan, published_at: '2027-01-01T08:00:00Z' }
const emails = { to_send: 0, waiting: 0, sent: 40, failed: [], has_started: false }

const states = (...args) => stepsOfDay(...args).map(({ state }) => state)
const detail = (index, ...args) => stepsOfDay(...args)[index].detail

test('an empty date starts with papers', () => {
  const empty = { clashes: [], papers: [], rooms: [] }
  assert.deepEqual(states(empty, null, null), ['next', 'later', 'later', 'later', 'later'])
})

test('each finished step leads to the next one', () => {
  assert.deepEqual(states(day, null, null), ['done', 'done', 'next', 'later', 'later'])
  assert.deepEqual(states(day, plan, null), ['done', 'done', 'done', 'next', 'later'])
  const toSend = { ...emails, to_send: 42, sent: 0 }
  assert.deepEqual(states(day, published, toSend).slice(3), ['done', 'next'])
  assert.deepEqual(states(day, published, emails).slice(3), ['done', 'done'])
})

test('too few seats are a problem, and only chosen rooms count', () => {
  const small = { ...day, rooms: [{ is_chosen: true, seat_count: 41 }, day.rooms[1]] }
  const [, rooms] = stepsOfDay(small, null, null)
  assert.deepEqual([rooms.detail, rooms.isProblem, rooms.state], ['1 seat missing', true, 'next'])
})

test('a change after publishing leads back to the plan', () => {
  const outdated = { ...published, is_outdated: true }
  assert.deepEqual(states(day, outdated, emails), ['done', 'done', 'next', 'done', 'done'])
})

test('failed emails still have to be sent', () => {
  assert.equal(detail(4, day, published, { ...emails, failed: [{}] }), '1 to send')
  const late = { ...emails, to_send: 3, has_started: true }
  assert.equal(detail(4, day, published, late), '3 not sent')
  assert.equal(detail(4, day, published, { ...emails, waiting: 9 }), 'Sending 9')
})

test('there is one next action, and none that would not work', () => {
  const key = (...args) => nextAction(...args)?.key
  const toSend = { ...emails, to_send: 42, sent: 0 }
  assert.equal(key({ ...day, papers: [] }, null, null), 'papers')
  assert.match(nextAction({ ...day, clashes: [{}] }, plan, null).title, /clashes/)
  assert.equal(key({ ...day, rooms: [] }, null, null), 'rooms')
  assert.equal(key(day, null, null), 'plan')
  assert.equal(key(day, plan, null), 'publish')
  assert.equal(key(day, published, toSend), 'emails')
  assert.equal(key(day, published, emails), 'ready')
  // The warning of an out-of-date plan has its own button.
  assert.equal(key(day, { ...plan, is_outdated: true }, null), undefined)
  assert.equal(key(day, published, { ...toSend, has_started: true }), undefined)
  assert.equal(key(day, published, { ...emails, waiting: 9 }), undefined)
})
