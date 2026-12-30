import { useEffect, useState } from 'react'

const SLOW_AFTER = 3000 // milliseconds

// Shown while the app starts. Explains why, if that takes long.
export default function Loading() {
  const [isSlow, setIsSlow] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER)
    return () => clearTimeout(timer)
  }, [])

  return (
    <p role="status">
      {isSlow ? 'Starting the server. This can take a minute or two…' : 'Loading…'}
    </p>
  )
}
