import { floorText, paperName, seatsByPaper } from '../printing.js'
import PrintHeading from './PrintHeading.jsx'

// For everyone to see, so it shows roll numbers and never names.
export default function NoticeBoard({ plan }) {
  return (
    <div className="sheet">
      <PrintHeading plan={plan} />
      {plan.rooms.map((room) => (
        <section key={room.id} className="notice-room">
          <h3>
            Room {room.name}, {room.building_name}, {floorText(room.floor)}
          </h3>
          {seatsByPaper(plan.papers, room.seats).map(({ paper, seats }) => (
            <div key={paper.id}>
              <h4>
                {paperName(paper)} ({seats.length})
              </h4>
              <ul className="roll-numbers">
                {seats.map((seat) => (
                  <li key={seat.roll_number}>{seat.roll_number}</li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      ))}
    </div>
  )
}
