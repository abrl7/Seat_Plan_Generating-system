import { paperName, seatsByPaper } from '../printing.js'
import PrintHeading from './PrintHeading.jsx'

// For invigilators, so this one does show names. Every room starts on a new page.
export default function AttendanceSheets({ plan }) {
  return plan.rooms.map((room) => (
    <section key={room.id} className="sheet attendance">
      <PrintHeading plan={plan} room={room} />
      {seatsByPaper(plan.papers, room.seats).map(({ paper, seats }) => (
        <div key={paper.id} className="attendance-paper">
          <table>
            {/* Browsers repeat a table's head on every page it continues on, so each
                page says which room and paper it belongs to. */}
            <thead>
              <tr>
                <th colSpan={5}>
                  Room {room.name}, {room.building_code} · {paperName(paper)} (
                  {seats.length})
                </th>
              </tr>
              <tr>
                <th scope="col">No.</th>
                <th scope="col">Roll number</th>
                <th scope="col">Name</th>
                <th scope="col">Seat</th>
                <th scope="col" className="signature">
                  Signature
                </th>
              </tr>
            </thead>
            <tbody>
              {seats.map((seat, index) => (
                <tr key={seat.roll_number}>
                  <td>{index + 1}</td>
                  <td>{seat.roll_number}</td>
                  <td>{seat.full_name}</td>
                  <td>
                    {seat.bench}, {seat.seat_number}
                  </td>
                  <td />
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      <p className="totals">
        <span>Students: {room.seats.length}</span>
        <span>Present:</span>
        <span>Absent:</span>
        <span>Invigilator:</span>
      </p>
    </section>
  ))
}
