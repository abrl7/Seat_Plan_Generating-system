import { useState } from 'react'

// Searches students when submitted. Give it a key of the current search, so the
// box follows when the search changes from outside.
export default function SearchForm({ search, clearLabel, onSearch }) {
  const [text, setText] = useState(search)

  function handleSubmit(event) {
    event.preventDefault()
    onSearch(text.trim())
  }

  return (
    <form role="search" className="search" onSubmit={handleSubmit}>
      <input
        type="search"
        aria-label="Search by roll number or name"
        placeholder="Roll number or name"
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      <button type="submit">Search</button>
      {search && (
        <button type="button" onClick={() => onSearch('')}>
          {clearLabel}
        </button>
      )}
    </form>
  )
}
