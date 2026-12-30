import { useLayoutEffect, useRef } from 'react'
import { paperName, publicSeats, seatsByPaper } from '../printing.js'
import { seatGrid, styleOfPapers } from '../seatPlan.js'
import PrintHeading from './PrintHeading.jsx'
import SeatGrid from './SeatGrid.jsx'

const MOST_ENLARGED = 1.4 // so that a tiny room doesn't get huge letters
const SEAT_WIDTHS = ['4.5rem', '6rem', '8rem', '10rem', '12rem']

// One page per room with the drawing of its benches. For everyone to see, so it
// shows roll numbers and never names.
export default function DoorPages({ plan }) {
  const styles = styleOfPapers(plan.papers)
  return (
    <div className="preview-scroll">
      {plan.rooms.map((room) => (
        <section key={room.id} className="sheet door-page">
          <PrintHeading plan={plan} room={room} />
          <ul className="legend">
            {seatsByPaper(plan.papers, room.seats).map(({ paper }) => (
              <li key={paper.id}>
                <span className={`paper-mark ${styles.get(paper.id).color}`}>
                  {styles.get(paper.id).letter}
                </span>{' '}
                {paperName(paper)}
              </li>
            ))}
          </ul>
          <FitToPage>
            <SeatGrid grid={seatGrid(room.benches, publicSeats(room.seats))} styles={styles} />
          </FitToPage>
        </section>
      ))}
    </div>
  )
}

// Rooms have very different sizes, but each must fit on one page.
function FitToPage({ children }) {
  const spaceRef = useRef(null)
  const drawingRef = useRef(null)

  useLayoutEffect(() => {
    fitDrawing(drawingRef.current, spaceRef.current)
  }, [children])

  return (
    <div className="fit" ref={spaceRef}>
      <div className="fit-drawing" ref={drawingRef}>
        {children}
      </div>
    </div>
  )
}

// Try each seat width, and keep the one that lets the letters be largest. In wide
// seats a roll number needs fewer lines, which suits rooms with many rows.
function fitDrawing(drawing, space) {
  const results = SEAT_WIDTHS.map((width) => ({
    width,
    zoom: findZoom(drawing, space, width),
  }))
  const best = results.reduce((a, b) => (b.zoom > a.zoom ? b : a))
  drawing.style.setProperty('--seat-width', best.width)
  // A little smaller, because printing rounds sizes differently from the screen.
  drawing.style.zoom = best.zoom * 0.97
}

// We use "zoom" and not "transform: scale()". A transform only changes how it looks:
// the browser would still split the full-size drawing over pages and lose rows.
function findZoom(drawing, space, width) {
  drawing.style.setProperty('--seat-width', width)
  const available = space.getBoundingClientRect()
  let zoom = MOST_ENLARGED
  let largest = 0
  // Roll numbers can wrap differently at each size, so the first answer is only close.
  // Measure again and correct it, and remember the largest zoom that really fitted.
  for (let tries = 0; tries < 10; tries++) {
    drawing.style.zoom = zoom
    const size = drawing.getBoundingClientRect()
    const ratio = Math.min(
      available.width / size.width,
      available.height / size.height,
    )
    if (ratio >= 1) largest = Math.max(largest, zoom)
    if (ratio >= 1 && (ratio < 1.03 || zoom === MOST_ENLARGED)) break
    zoom = Math.min(zoom * ratio * 0.995, MOST_ENLARGED)
  }
  return largest
}
