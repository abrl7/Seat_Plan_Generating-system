// Keeps unsaved layouts in the browser, so a refresh or a closed tab doesn't
// lose work. Each admin has their own drafts, in case they share a device.
//
// Browsers can refuse to store data, for example in private windows. The editor
// still works then, only without drafts.

const keyFor = (userId, roomId) => `layout-draft-${userId}-${roomId}`

export function readDraft(userId, roomId) {
  try {
    return JSON.parse(localStorage.getItem(keyFor(userId, roomId)))
  } catch {
    return null
  }
}

// A draft is { version, benches }, or null to remove it.
export function writeDraft(userId, roomId, draft) {
  try {
    if (draft) localStorage.setItem(keyFor(userId, roomId), JSON.stringify(draft))
    else localStorage.removeItem(keyFor(userId, roomId))
  } catch {
    // Nothing we can do, and nothing is broken.
  }
}
