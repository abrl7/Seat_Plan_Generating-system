// Preparing a published plan for printing. Plain functions, so they can be tested
// without a browser.

export const paperName = ({ subject, code }) => (code ? `${subject} (${code})` : subject)

export function floorText(floor) {
  if (floor === 0) return 'ground floor'
  return floor < 0 ? `basement ${-floor}` : `floor ${floor}`
}

// The students of a room under their papers. Papers without students are left out.
export function seatsByPaper(papers, seats) {
  return papers
    .map((paper) => ({
      paper,
      seats: seats.filter((seat) => seat.paper_id === paper.id),
    }))
    .filter((group) => group.seats.length > 0)
}

// Seats without the names, for pages that everyone can see.
export const publicSeats = (seats) =>
  seats.map((seat) => {
    const copy = { ...seat }
    delete copy.full_name
    return copy
  })
