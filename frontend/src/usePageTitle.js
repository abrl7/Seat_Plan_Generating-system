import { useEffect } from 'react'

const APP_NAME = 'Exam Seat Plan Generator'

// The name in the browser's tab, history and bookmarks.
export function usePageTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} - ${APP_NAME}` : APP_NAME
  }, [title])
}
