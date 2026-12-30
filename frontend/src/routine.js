// Wording and counting that the exam pages share.

export const studentText = (count) => (count === 1 ? '1 student' : `${count} students`)

// Resitting students are added one by one, on top of the batches.
export const countPaper = (paper) =>
  paper.batches.reduce((total, batch) => total + batch.student_count, paper.resit_count)

export const countDay = (day) =>
  day.papers.reduce((total, paper) => total + countPaper(paper), 0)
