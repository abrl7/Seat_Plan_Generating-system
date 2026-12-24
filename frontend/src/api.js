// All calls to the backend live here, so pages don't repeat fetch code.

export async function getHealth() {
  const response = await fetch('/api/health')
  // 503 still carries a useful answer: the API works but the database doesn't.
  if (!response.ok && response.status !== 503) {
    throw new Error(`Health check failed with status ${response.status}`)
  }
  return response.json()
}
