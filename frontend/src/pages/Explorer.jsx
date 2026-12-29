import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { getItem } from '../api.js'
import ItemList from '../components/ItemList.jsx'
import { useUser } from '../useUser.js'

// Moves down through a list of levels, such as faculty, building and room.
// The address holds the ids opened so far. For example, /structure/1/4 shows
// the courses of department 4 in faculty 1.
export default function Explorer({ basePath, levels }) {
  const address = useParams()['*']
  // The key gives each address its own state, so nothing carries over.
  return (
    <ExplorerLevel
      key={`${basePath}/${address}`}
      basePath={basePath}
      levels={levels}
      ids={address.split('/').filter(Boolean)}
    />
  )
}

// Load every opened item, and check that each one belongs to the one before it.
async function loadTrail(levels, ids) {
  const isValid = ids.length < levels.length && ids.every((id) => /^\d+$/.test(id))
  if (!isValid) throw new Error('This page does not exist.')

  const trail = await Promise.all(ids.map((id, index) => getItem(levels[index].path, id)))
  const isConnected = trail.every(
    (item, index) => index === 0 || item[levels[index].parentField] === trail[index - 1].id,
  )
  if (!isConnected) throw new Error('This page does not exist.')
  return trail
}

function ExplorerLevel({ basePath, levels, ids }) {
  const user = useUser()
  const [trail, setTrail] = useState(null)
  const [error, setError] = useState('')
  const address = ids.join('/')

  useEffect(() => {
    let ignore = false
    loadTrail(levels, address.split('/').filter(Boolean)).then(
      (result) => !ignore && setTrail(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [levels, address])

  if (error) {
    return (
      <p className="error" role="alert">
        {error} <Link to={basePath}>Go to all faculties</Link>
      </p>
    )
  }
  if (!trail) return <p>Loading…</p>

  const depth = trail.length
  const level = levels[depth]
  const canEdit =
    !level.readOnly && (!level.superAdminOnly || user.role === 'super_admin')
  const isLastLevel = depth === levels.length - 1
  const linkTo = (...path) => `${basePath}/${path.join('/')}`

  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        {depth > 0 && <Link to={basePath}>All faculties</Link>}
        {trail.map((item, index) => {
          const description = levels[index].describe(item)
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
        canEdit={canEdit}
        linkTo={isLastLevel ? undefined : (item) => linkTo(...ids, item.id)}
      />
    </>
  )
}
