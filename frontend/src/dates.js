// The server sends dates as 2027-01-05 and times as 10:00:00. These show them the
// way this browser's language does.

export function formatDate(date) {
  // Without a time, JavaScript would read the date as UTC and could show the day
  // before.
  return new Date(`${date}T00:00`).toLocaleDateString(undefined, {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

export function formatTime(time) {
  return new Date(`2000-01-01T${time}`).toLocaleTimeString(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  })
}

// A moment in time, such as "2027-01-05T09:30:00Z", in the reader's own time zone.
// Without the Z, it is a time at the university and is shown as it is.
export const formatMoment = (text) =>
  new Date(text).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
