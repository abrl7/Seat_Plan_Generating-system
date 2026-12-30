// Working with a room's layout. Plain functions, so they can be tested without
// a browser.
//
// A grid is a list of rows, and each row is a list of cells. A cell is either
// null (a gap) or a bench: { seats, is_broken }. The functions never change the
// grid they are given. They return a new one, which is what makes Undo easy.

export const MAX_ROWS = 30
export const MAX_COLUMNS = 20
export const MAX_SEATS = 6

export function fillGrid(rows, columns, seats) {
  return Array.from({ length: rows }, () =>
    Array.from({ length: columns }, () => ({ seats, is_broken: false })),
  )
}

// The server stores only benches, each with its position.
export function gridFromBenches(benches) {
  const rows = Math.max(0, ...benches.map((bench) => bench.row_number))
  const columns = Math.max(0, ...benches.map((bench) => bench.column_number))
  const grid = Array.from({ length: rows }, () => Array(columns).fill(null))
  for (const { row_number, column_number, seats, is_broken } of benches) {
    grid[row_number - 1][column_number - 1] = { seats, is_broken }
  }
  return grid
}

export function benchesFromGrid(grid) {
  return grid.flatMap((row, r) =>
    row.flatMap((cell, c) =>
      cell ? [{ row_number: r + 1, column_number: c + 1, ...cell }] : [],
    ),
  )
}

export function isSameLayout(gridA, gridB) {
  return JSON.stringify(benchesFromGrid(gridA)) === JSON.stringify(benchesFromGrid(gridB))
}

// A tool is { type: 'seats', seats: 2 }, { type: 'gap' } or { type: 'broken' }.
function applyTool(cell, tool) {
  if (tool.type === 'gap') return null
  if (tool.type === 'broken') return cell && { ...cell, is_broken: !cell.is_broken }
  return { seats: tool.seats, is_broken: false }
}

export function paintCell(grid, r, c, tool) {
  return grid.map((row, i) =>
    i === r ? row.map((cell, j) => (j === c ? applyTool(cell, tool) : cell)) : row,
  )
}

export function paintRow(grid, r, tool) {
  return grid.map((row, i) => (i === r ? row.map((cell) => applyTool(cell, tool)) : row))
}

export function copyRow(grid, r) {
  return grid.toSpliced(r + 1, 0, grid[r])
}

export function addEmptyRow(grid, r) {
  return grid.toSpliced(r + 1, 0, Array(grid[r].length).fill(null))
}

export function removeRow(grid, r) {
  return grid.toSpliced(r, 1)
}

// Turns rows into columns. Every column action is the row action on a turned
// grid, so we don't have to write each one twice.
function turn(grid) {
  return (grid[0] ?? []).map((_, c) => grid.map((row) => row[c]))
}

const onColumns = (rowAction) => (grid, c, tool) =>
  turn(rowAction(turn(grid), c, tool))

export const paintColumn = onColumns(paintRow)
export const copyColumn = onColumns(copyRow)
export const addEmptyColumn = onColumns(addEmptyRow)
export const removeColumn = onColumns(removeRow)

// 0 -> A, 25 -> Z, 26 -> AA
export function letterFor(index) {
  const last = String.fromCharCode(65 + (index % 26))
  return index < 26 ? last : letterFor(Math.floor(index / 26) - 1) + last
}

// Labels as printed on a seat plan: A1, A2, B1. Gaps get no number and empty
// rows get no letter, so the labels match what you count in the real room.
export function labelGrid(grid) {
  let lettersUsed = 0
  return grid.map((row) => {
    if (!row.some(Boolean)) return { letter: null, cells: row.map(() => null) }
    const letter = letterFor(lettersUsed++)
    let number = 0
    return { letter, cells: row.map((cell) => (cell ? `${letter}${++number}` : null)) }
  })
}

export const seatText = (count) => (count === 1 ? '1 seat' : `${count} seats`)
export const benchText = (count) => (count === 1 ? '1 bench' : `${count} benches`)

export function countGrid(grid) {
  const benches = grid.flat().filter(Boolean)
  const usable = benches.filter((bench) => !bench.is_broken)
  return {
    benches: usable.length,
    seats: usable.reduce((total, bench) => total + bench.seats, 0),
    broken: benches.length - usable.length,
  }
}
