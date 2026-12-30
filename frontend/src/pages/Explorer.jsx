import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { getItem } from '../api.js'
import ItemList from '../components/ItemList.jsx'
import PageHeader, { PageError } from '../components/PageHeader.jsx'
import { useUser } from '../useUser.js'

// Moves down through a list of levels, such as faculty, building and room.
// The address holds the ids opened so far. For example, /structure/1/4 shows
// the courses of department 4 in faculty 1.
//
// Detail is optional: a component that shows one item of the last level.
export default function Explorer({
  basePath,
  levels,
  Detail,
  rootLabel = 'All faculties',
}) {
  const address = useParams()['*']
  // The key gives each address its own state, so nothing carries over.
  return (
    <ExplorerLevel
      key={`${basePath}/${address}`}
      basePath={basePath}
      levels={levels}
      Detail={Detail}
      rootLabel={rootLabel}
      ids={address.split('/').filter(Boolean)}
    />
  )
}

// Load every opened item, and check that each one belongs to the one before it.
async function loadTrail(levels, maxDepth, ids) {
  const isValid = ids.length <= maxDepth && ids.every((id) => /^\d+$/.test(id))
  if (!isValid) throw new Error('This page does not exist.')

  const trail = await Promise.all(ids.map((id, index) => getItem(levels[index].path, id)))
  const isConnected = trail.every(
    (item, index) => index === 0 || item[levels[index].parentField] === trail[index - 1].id,
  )
  if (!isConnected) throw new Error('This page does not exist.')
  return trail
}

function ExplorerLevel({ basePath, levels, Detail, rootLabel, ids }) {
  const user = useUser()
  const [trail, setTrail] = useState(null)
  const [error, setError] = useState('')
  const address = ids.join('/')
  const maxDepth = Detail ? levels.length : levels.length - 1

  useEffect(() => {
    let ignore = false
    loadTrail(levels, maxDepth, address.split('/').filter(Boolean)).then(
      (result) => !ignore && setTrail(result),
      (problem) => !ignore && setError(problem.message),
    )
    return () => {
      ignore = true
    }
  }, [levels, maxDepth, address])

  if (error) {
    return <PageError message={error} to={basePath} label={rootLabel} />
  }
  if (!trail) return <p>Loading…</p>

  const depth = trail.length
  const level = levels[depth] // undefined when one item of the last level is open
  const canEdit =
    !level?.readOnly && (!level?.superAdminOnly || user.role === 'super_admin')
  const linkTo = (...path) => `${basePath}/${path.join('/')}`

  // An opened item gives the page its name. Its list then gets a smaller heading.
  const opened = trail.at(-1)
  const openedLevel = levels[depth - 1]
  const title = opened
    ? (openedLevel.title ?? openedLevel.describe)(opened)
    : level.plural
  const pagesAbove = opened
    ? [
        { to: basePath, label: rootLabel },
        ...trail.slice(0, -1).map((item, index) => ({
          to: linkTo(...ids.slice(0, index + 1)),
          label: levels[index].describe(item),
        })),
      ]
    : []

  return (
    <>
      <PageHeader title={title} trail={pagesAbove} />
      {level ? (
        <>
          <ItemList
            level={level}
            showHeading={depth > 0}
            parentId={trail.at(-1)?.id}
            canEdit={canEdit}
            linkTo={depth < maxDepth ? (item) => linkTo(...ids, item.id) : undefined}
          />
          {level.Extra && <level.Extra parent={trail.at(-1)} />}
        </>
      ) : (
        <Detail item={trail.at(-1)} />
      )}
    </>
  )
}
