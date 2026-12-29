import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { getItem } from '../api.js'
import ItemList from '../components/ItemList.jsx'
import { LEVELS } from '../levels.js'
import { useUser } from '../useUser.js'

// The address holds the ids opened so far, from faculty down. For example,
// /structure/1/4 shows the courses of department 4 in faculty 1.
export default function AcademicStructure() {
  const address = useParams()['*']
  // The key gives each address its own state, so nothing carries over.
  return <StructureLevel key={address} ids={address.split('/').filter(Boolean)} />
}

// Load every opened item, and check that each one belongs to the one before it.
async function loadTrail(ids) {
  const isValid = ids.length < LEVELS.length && ids.every((id) => /^\d+$/.test(id))
  if (!isValid) throw new Error('This page does not exist.')

  const trail = await Promise.all(ids.map((id, index) => getItem(LEVELS[index].path, id)))
  const isConnected = trail.every(
    (item, index) => index === 0 || item[LEVELS[index].parentField] === trail[index - 1].id,
  )
  if (!isConnected) throw new Error('This page does not exist.')
  return trail
}

function StructureLevel({ ids }) {
  const user = useUser()
  const [trail, setTrail] = useState(null)
  const [error, setError] = useState('')
  const address = ids.join('/')

  useEffect(() => {
    let ignore = false
    loadTrail(address.split('/').filter(Boolean)).then(
      (result) => !ignore && setTrail(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [address])

  if (error) {
    return (
      <p className="error" role="alert">
        {error} <Link to="/structure">Go to all faculties</Link>
      </p>
    )
  }
  if (!trail) return <p>Loading…</p>

  const depth = trail.length
  const level = LEVELS[depth]
  const isLastLevel = depth === LEVELS.length - 1
  const linkTo = (...path) => `/structure/${path.join('/')}`

  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        {depth > 0 && <Link to="/structure">All faculties</Link>}
        {trail.map((item, index) => {
          const description = LEVELS[index].describe(item)
          return index === depth - 1 ? (
            <span key={index} aria-current="page">
              {description}
            </span>
          ) : (
            <Link key={index} to={linkTo(...ids.slice(0, index + 1))}>
              {description}
            </Link>
          )
        })}
      </nav>
      <ItemList
        level={level}
        parentId={trail.at(-1)?.id}
        canEdit={!level.superAdminOnly || user.role === 'super_admin'}
        linkTo={isLastLevel ? undefined : (item) => linkTo(...ids, item.id)}
      />
    </>
  )
}
