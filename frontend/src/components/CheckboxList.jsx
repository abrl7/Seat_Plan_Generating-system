import { useState } from 'react'

const FILTER_FROM = 10 // shorter lists don't need a filter

// A form field for choosing several options. The value is a list.
export default function CheckboxList({ label, options, value, onChange }) {
  const [filter, setFilter] = useState('')
  const words = filter.toLowerCase().split(/\s+/).filter(Boolean)
  // Chosen options stay visible, so you can't forget one that is filtered out.
  const visible = options.filter(
    (option) =>
      value.includes(option.value) ||
      words.every((word) => option.label.toLowerCase().includes(word)),
  )

  function toggle(option) {
    onChange(
      value.includes(option.value)
        ? value.filter((chosen) => chosen !== option.value)
        : [...value, option.value],
    )
  }

  return (
    <fieldset className="checkboxes">
      <legend>
        {label} ({value.length} chosen)
      </legend>
      {options.length > FILTER_FROM && (
        <input
          type="search"
          aria-label={`Filter ${label.toLowerCase()}`}
          placeholder="Type to filter"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
          // Enter would otherwise submit the whole form.
          onKeyDown={(event) => event.key === 'Enter' && event.preventDefault()}
        />
      )}
      <div className="options">
        {visible.map((option) => (
          <label key={option.value}>
            <input
              type="checkbox"
              checked={value.includes(option.value)}
              disabled={option.disabled}
              onChange={() => toggle(option)}
            />
            {option.label}
          </label>
        ))}
        {visible.length === 0 && <p className="hint">Nothing matches.</p>}
      </div>
    </fieldset>
  )
}
