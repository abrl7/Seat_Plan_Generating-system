import assert from 'node:assert/strict'
import { test } from 'node:test'
import { floorText, paperName, publicSeats, seatsByPaper } from './printing.js'

const papers = [
  { id: 1, subject: 'Maths', code: 'M1' },
  { id: 2, subject: 'Physics', code: null },
  { id: 3, subject: 'Law', code: null },
]

test('students are listed under their papers', () => {
  const seats = [
    { roll_number: 'R1', paper_id: 2 },
    { roll_number: 'R2', paper_id: 1 },
    { roll_number: 'R3', paper_id: 2 },
  ]
  assert.deepEqual(
    seatsByPaper(papers, seats).map(({ paper, seats }) => [
      paperName(paper),
      seats.map((seat) => seat.roll_number),
    ]),
    [
      ['Maths (M1)', ['R2']],
      ['Physics', ['R1', 'R3']],
    ],
  )
})

test('public pages get no names', () => {
  const seat = { roll_number: 'R1', full_name: 'Ram Sharma', paper_id: 1 }
  assert.deepEqual(publicSeats([seat]), [{ roll_number: 'R1', paper_id: 1 }])
})

test('floors have names people use', () => {
  assert.deepEqual([-1, 0, 2].map(floorText), ['basement 1', 'ground floor', 'floor 2'])
})
