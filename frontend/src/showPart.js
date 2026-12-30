// Brings a part of the current page into view, for buttons that lead to a form further
// down. Focus moves too, so that the Tab key continues from there.
export function showPart(id) {
  const part = document.getElementById(id)
  if (!part) return
  const closed = part.closest('details:not([open])')
  if (closed) closed.open = true
  part.scrollIntoView({ block: 'start' })
  part.focus({ preventScroll: true })
}
