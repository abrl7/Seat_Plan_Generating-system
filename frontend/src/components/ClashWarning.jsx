// Lists students who have more than one paper on the same date.
export default function ClashWarning({ clashes }) {
  if (clashes.length === 0) return null
  return (
    <div className="notice warning" role="status">
      <p>
        {clashes.length === 1
          ? '1 student has more than one paper on this date:'
          : `${clashes.length} students have more than one paper on this date:`}
      </p>
      <ul>
        {clashes.map((clash) => (
          <li key={clash.student_id}>
            {clash.roll_number} {clash.full_name}: {clash.subjects.join(', ')}
          </li>
        ))}
      </ul>
    </div>
  )
}
