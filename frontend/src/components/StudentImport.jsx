import { useState } from 'react'
import { importStudents } from '../api.js'

// Starts with the invisible mark that tells Excel the file is UTF-8.
const TEMPLATE = `data:text/csv;charset=utf-8,${encodeURIComponent(
  '\ufeffroll_number,full_name,email,section\r\n',
)}`

async function readText(file) {
  if (file.size > 1_000_000) throw new Error('This file is too large.')
  try {
    // fatal: refuse other encodings, instead of silently damaging names.
    return new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
  } catch {
    throw new Error("Can't read this file. In Excel, save it as CSV UTF-8 and try again.")
  }
}

const count = (number, word) => `${number} ${word}${number === 1 ? '' : 's'}`

// Imports a batch's students in two steps: check the file, then save it. The
// server checks everything again when saving.
export default function StudentImport({ parent: batch }) {
  const [file, setFile] = useState(null) // { name, text }
  const [report, setReport] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function run(action) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (problem) {
      setError(problem.message)
    }
    setBusy(false)
  }

  function handleChoose(event) {
    const chosen = event.target.files[0]
    // Lets the same file be chosen again after it was corrected in Excel.
    event.target.value = ''
    if (!chosen) return
    setReport(null)
    setFile(null)
    run(async () => {
      const text = await readText(chosen)
      setReport(await importStudents(batch.id, text, false))
      setFile({ name: chosen.name, text })
    })
  }

  function handleSave() {
    run(async () => setReport(await importStudents(batch.id, file.text, true)))
  }

  function handleCancel() {
    setReport(null)
    setFile(null)
    setError('')
  }

  return (
    <details className="add">
      <summary>Import students from a CSV file</summary>
      <p className="hint">
        In Excel, choose Save As, then CSV UTF-8. The first row must hold the headings
        roll_number, full_name, email and section.{' '}
        <a href={TEMPLATE} download="students.csv">
          Download an empty file
        </a>
      </p>
      <label className="file">
        Choose a file. Nothing is saved yet.
        <input type="file" accept=".csv,text/csv" disabled={busy} onChange={handleChoose} />
      </label>

      {busy && <p>Working…</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {report && (
        <div className="notice" role="status">
          <Report report={report} fileName={file.name} />
          {!report.saved && (
            <div className="actions">
              {report.errors.length === 0 && report.new.length + report.changed.length > 0 && (
                <button className="primary" disabled={busy} onClick={handleSave}>
                  Save {count(report.new.length + report.changed.length, 'student')}
                </button>
              )}
              <button disabled={busy} onClick={handleCancel}>
                Cancel
              </button>
            </div>
          )}
        </div>
      )}
    </details>
  )
}

function Report({ report, fileName }) {
  const { saved, errors, changed, unchanged, ignored_columns } = report
  const withoutEmail = report.new.filter((student) => !student.email).length

  return (
    <>
      <p>
        <strong>{fileName}</strong>
        {saved ? ' is saved: ' : ': '}
        {report.new.length} new, {changed.length} changed, {unchanged} unchanged
        {errors.length > 0 && `, ${count(errors.length, 'problem')}`}.
      </p>
      {errors.length > 0 && (
        <>
          <p>Nothing can be saved until these are fixed. Correct the file and choose it again.</p>
          <ShortList
            className="problems"
            items={errors}
            show={({ row, message }) => `Row ${row}: ${message}`}
          />
        </>
      )}
      {ignored_columns.length > 0 && (
        <p>These columns are not used: {ignored_columns.join(', ')}.</p>
      )}
      {withoutEmail > 0 && (
        <p>{count(withoutEmail, 'new student')} without an email can&apos;t be notified.</p>
      )}
      {!saved && changed.length > 0 && (
        <>
          <h3>Changes</h3>
          <ShortList items={changed} show={describeChanges} />
        </>
      )}
      {!saved && report.new.length > 0 && (
        <>
          <h3>New</h3>
          <ShortList
            items={report.new}
            show={(student) =>
              `${student.roll_number} ${student.full_name}, Section ${student.section_name}, ${student.email ?? 'no email'}`
            }
          />
        </>
      )}
    </>
  )
}

function describeChanges({ roll_number, full_name, changes }) {
  const parts = changes.map(
    (change) => `${change.field} ${change.old ?? '(none)'} → ${change.new}`,
  )
  return `${roll_number} ${full_name}: ${parts.join(', ')}`
}

const SHORT = 5

// The first few items, with a button for the rest.
function ShortList({ items, show, className }) {
  const [showAll, setShowAll] = useState(false)
  const visible = showAll ? items : items.slice(0, SHORT)
  return (
    <>
      <ul className={className}>
        {visible.map((item, index) => (
          <li key={index}>{show(item)}</li>
        ))}
      </ul>
      {visible.length < items.length && (
        <button onClick={() => setShowAll(true)}>Show all {items.length}</button>
      )}
    </>
  )
}
