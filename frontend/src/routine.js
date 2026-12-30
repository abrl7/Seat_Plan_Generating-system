// Wording and counting that the exam pages share.

export const studentText = (count) => (count === 1 ? '1 student' : `${count} students`)

// Neighbours with the same paper are counted in pairs.
export const pairText = (count) => (count === 1 ? '1 pair' : `${count} pairs`)

// Resitting students are added one by one, on top of the batches.
export const countPaper = (paper) =>
  paper.batches.reduce((total, batch) => total + batch.student_count, paper.resit_count)

export const countDay = (day) =>
  day.papers.reduce((total, paper) => total + countPaper(paper), 0)

// Where a date stands, for the list of dates. The page of the date knows more, such as
// whether a plan is out of date.
export function statusOfDay(day) {
  if (day.plan_status === 'published') return { text: 'Published', isDone: true }
  if (day.clashes.length > 0) return { text: 'Next: solve the clashes' }
  if (day.plan_status === 'draft') return { text: 'Draft seat plan' }
  if (day.papers.length === 0) return { text: 'Next: add papers' }
  if (day.room_count === 0 || day.seat_count < countDay(day)) {
    return { text: 'Next: choose rooms' }
  }
  return { text: 'Next: make the seat plan' }
}
