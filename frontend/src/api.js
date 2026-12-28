// All calls to the backend live here, so pages don't repeat fetch code.

async function request(path, { method = 'GET', body } = {}) {
  let response
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error("Can't reach the server. Check your connection.")
  }

  if (!response.ok) throw new Error(await readError(response))
  return response.status === 204 ? null : response.json()
}

async function readError(response) {
  const data = await response.json().catch(() => null)
  // Our own errors are a sentence. FastAPI's validation errors are a list.
  if (typeof data?.detail === 'string') return data.detail
  if (Array.isArray(data?.detail)) {
    return data.detail.map((item) => `${item.loc.at(-1)}: ${item.msg}`).join('. ')
  }
  return 'The server is not responding properly. Is the backend running?'
}

export const listItems = (path, filters) =>
  request(`${path}?${new URLSearchParams(filters)}`)

export const createItem = (path, data) =>
  request(path, { method: 'POST', body: data })

export const updateItem = (path, id, changes) =>
  request(`${path}/${id}`, { method: 'PATCH', body: changes })

export const deleteItem = (path, id) =>
  request(`${path}/${id}`, { method: 'DELETE' })
