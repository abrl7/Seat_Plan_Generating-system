// The benches of a room, seen from the back, with who sits where. With onChoose,
// every seat becomes a button.
export default function SeatGrid({ grid, styles, selectedId, onChoose }) {
  // Every bench is equally wide, like in the seating engine.
  const mostSeats = Math.max(...grid.flat().map((bench) => bench?.students.length ?? 0))
  return (
    <div className="grid-scroll" tabIndex={0} role="group" aria-label="Seats">
      <table className="bench-grid" style={{ '--most-seats': mostSeats }}>
        <caption>Front of the room</caption>
        <tbody>
          {grid.map((row, r) => (
            <tr key={r}>
              {row.map((bench, c) => (
                <td key={c}>
                  {bench ? (
                    <Bench
                      bench={bench}
                      styles={styles}
                      selectedId={selectedId}
                      onChoose={
                        onChoose &&
                        ((student, index) =>
                          onChoose(student, {
                            row_number: r + 1,
                            column_number: c + 1,
                            seat_number: index + 1,
                          }))
                      }
                    />
                  ) : (
                    <div className="aisle" />
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Bench({ bench, styles, selectedId, onChoose }) {
  return (
    <div className={bench.is_broken ? 'plan-bench broken' : 'plan-bench'}>
      <small>
        {bench.label}
        {bench.is_broken && ' broken'}
      </small>
      {!bench.is_broken && (
        <div className="plan-seats">
          {bench.students.map((student, index) => (
            <Seat
              key={index}
              student={student}
              place={`bench ${bench.label}, seat ${index + 1}`}
              style={styles.get(student?.paper_id)}
              isSelected={Boolean(selectedId) && student?.student_id === selectedId}
              isMoving={Boolean(selectedId)}
              onChoose={onChoose && (() => onChoose(student, index))}
            />
          ))}
        </div>
      )}
    </div>
  )
}

function Seat({ student, place, style, isSelected, isMoving, onChoose }) {
  const className = [
    'plan-seat',
    style?.color,
    student?.broken_rule && 'problem',
    isSelected && 'chosen',
  ]
    .filter(Boolean)
    .join(' ')
  const content = student ? (
    <>
      <strong>{style.letter}</strong> {student.roll_number}
    </>
  ) : (
    '–'
  )
  // An empty seat is only useful once a student is chosen.
  if (!onChoose || (!student && !isMoving)) {
    return (
      <div className={className} title={student?.full_name}>
        {content}
      </div>
    )
  }
  return (
    <button
      className={className}
      title={student?.full_name}
      aria-label={`${student ? student.roll_number : 'Empty seat'}, ${place}`}
      aria-pressed={isSelected}
      onClick={onChoose}
    >
      {content}
    </button>
  )
}
