// Turning a room of a seat plan into something that can be drawn. Plain
// functions, so they can be tested without a browser.

import { gridFromBenches, labelGrid, letterFor } from './layout.js'

const COLOR_COUNT = 8 // the .paper-0 to .paper-7 colors in index.css

// Each paper gets a letter as well as a color, for those who can't tell the
// colors apart, and because there can be more papers than colors.
export function styleOfPapers(papers) {
  return new Map(
    papers.map((paper, index) => [
      paper.id,
      { letter: letterFor(index), color: `paper-${index % COLOR_COUNT}` },
    ]),
  )
}

// Rows of cells, where a cell is null (a gap) or { label, is_broken, students }.
// students has one entry per seat, which is null if the seat is empty.
export function seatGrid(benches, seats) {
  const grid = gridFromBenches(benches)
  const labels = labelGrid(grid)
  const cells = grid.map((row, r) =>
    row.map(
      (bench, c) =>
        bench && {
          label: labels[r].cells[c],
          is_broken: bench.is_broken,
          students: Array(bench.seats).fill(null),
        },
    ),
  )
  for (const seat of seats) {
    cells[seat.row_number - 1][seat.column_number - 1].students[seat.seat_number - 1] = seat
  }
  return cells
}

// The rooms before and after one room of a plan. Empty rooms are skipped.
export function neighbourRooms(rooms, roomId) {
  const index = rooms.findIndex(({ id }) => id === roomId)
  return {
    previous: rooms.slice(0, index).findLast((room) => !room.is_empty),
    next: rooms.slice(index + 1).find((room) => !room.is_empty),
  }
}
