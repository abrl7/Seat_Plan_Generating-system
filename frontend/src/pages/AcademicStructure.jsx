import { useState } from 'react'
import ItemList from '../components/ItemList.jsx'
import { LEVELS } from '../levels.js'

export default function AcademicStructure() {
  // The items opened so far, e.g. [faculty, department]. Its length tells us
  // which level to show: two open items means we are looking at courses.
  const [trail, setTrail] = useState([])

  const depth = trail.length
  const level = LEVELS[depth]
  const parent = trail.at(-1)
  const isLastLevel = depth === LEVELS.length - 1

  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        <button onClick={() => setTrail([])} disabled={depth === 0}>
          All faculties
        </button>
        {trail.map((item, index) => (
          <button
            key={LEVELS[index].path}
            onClick={() => setTrail(trail.slice(0, index + 1))}
            disabled={index === depth - 1}
          >
            {LEVELS[index].describe(item)}
          </button>
        ))}
      </nav>
      {/* The key gives each level its own state, so nothing carries over. */}
      <ItemList
        key={`${level.path}-${parent?.id}`}
        level={level}
        parentId={parent?.id}
        onOpen={isLastLevel ? undefined : (item) => setTrail([...trail, item])}
      />
    </>
  )
}
