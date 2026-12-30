// All calls to the backend live here, so pages don't repeat fetch code.
// The browser adds the login cookie to each request by itself.

let onLoggedOut = () => {}

// Lets the app show the login page when any request finds the login has ended.
export function setLoggedOutHandler(handler) {
  onLoggedOut = handler
}

async function request(path, { method = 'GET', body, isFile = false } = {}) {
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

  if (response.status === 401) onLoggedOut()
  if (!response.ok) {
    const error = new Error(await readError(response))
    error.status = response.status
    throw error
  }
  if (response.status === 204) return null
  return isFile ? response.blob() : response.json()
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

export const getItem = (path, id) => request(`${path}/${id}`)

export const createItem = (path, data) =>
  request(path, { method: 'POST', body: data })

export const updateItem = (path, id, changes) =>
  request(`${path}/${id}`, { method: 'PATCH', body: changes })

export const deleteItem = (path, id) =>
  request(`${path}/${id}`, { method: 'DELETE' })

export const getRoutine = (examId) => request(`exams/${examId}/routine`)

export const getExamDay = (dayId) => request(`exam-days/${dayId}`)

export const saveDayRooms = (dayId, roomIds) =>
  request(`exam-days/${dayId}/rooms`, { method: 'PUT', body: { room_ids: roomIds } })

export const getPlan = (dayId) => request(`exam-days/${dayId}/plan`)

export const makePlan = (dayId, settings) =>
  request(`exam-days/${dayId}/plan`, { method: 'PUT', body: settings })

export const deletePlan = (dayId) =>
  request(`exam-days/${dayId}/plan`, { method: 'DELETE' })

export const updatePlan = (dayId, version) =>
  request(`exam-days/${dayId}/plan/update`, { method: 'POST', body: { version } })

export const publishPlan = (dayId, version) =>
  request(`exam-days/${dayId}/plan/publish`, { method: 'POST', body: { version } })

export const unpublishPlan = (dayId) =>
  request(`exam-days/${dayId}/plan/unpublish`, { method: 'POST' })

export const findPlanStudents = (dayId, search) =>
  request(`exam-days/${dayId}/plan/students?${new URLSearchParams({ search })}`)

// seat is { version, room_id, row_number, column_number, seat_number }.
export const movePlanStudent = (dayId, studentId, seat) =>
  request(`exam-days/${dayId}/plan/students/${studentId}`, { method: 'PUT', body: seat })

export const getPlanForPrinting = (dayId) => request(`exam-days/${dayId}/plan/print`)

export const getPlanAsExcel = (dayId) =>
  request(`exam-days/${dayId}/plan/excel`, { isFile: true })

export const getEmailStatus = (dayId) => request(`exam-days/${dayId}/emails`)

export const sendEmails = (dayId) =>
  request(`exam-days/${dayId}/emails`, { method: 'POST' })

// sendAt is a time at the university, such as "2027-01-05T08:00". Null: the usual time.
export const chooseEmailTime = (dayId, sendAt) =>
  request(`exam-days/${dayId}/email-time`, { method: 'PUT', body: { send_at: sendAt } })

export const getReminders = () => request('reminders')

export const getPlanRoom = (dayId, roomId) =>
  request(`exam-days/${dayId}/plan/rooms/${roomId}`)

export const listExamBatches = (examId) => request(`exams/${examId}/batches`)

export const getPaperStudents = (paperId) => request(`papers/${paperId}/students`)

export const addResit = (paperId, studentId) =>
  request(`papers/${paperId}/resits`, {
    method: 'POST',
    body: { student_id: studentId },
  })

export const removeResit = (paperId, studentId) =>
  request(`papers/${paperId}/resits/${studentId}`, { method: 'DELETE' })

// With save false, the server only checks the file.
export const importStudents = (batchId, csvText, save) =>
  request(`batches/${batchId}/import-students`, {
    method: 'POST',
    body: { csv_text: csvText, save },
  })

export const getLayout = (roomId) => request(`rooms/${roomId}/layout`)

export const saveLayout = (roomId, layout) =>
  request(`rooms/${roomId}/layout`, { method: 'PUT', body: layout })

export const logIn = (credentials) =>
  request('auth/login', { method: 'POST', body: credentials })

export const logOut = () => request('auth/logout', { method: 'POST' })

export const changePassword = (passwords) =>
  request('auth/password', { method: 'POST', body: passwords })

export const resetPassword = (userId, temporaryPassword) =>
  request(`users/${userId}/reset-password`, {
    method: 'POST',
    body: { temporary_password: temporaryPassword },
  })

const START_LIMIT = 120_000 // milliseconds
const RETRY_AFTER = 3000

// Returns null when nobody is logged in, which is not an error here.
//
// This is the first request of the app. A free server sleeps when nobody uses it and
// needs about a minute to start, so keep trying for a while.
export async function getMe() {
  const giveUpAt = Date.now() + START_LIMIT
  while (true) {
    const response = await fetch('/api/auth/me').catch(() => null)
    if (response?.status === 401) return null
    // While it starts, some hosts answer with a waiting page instead of an error.
    const user = response?.ok ? await response.json().catch(() => null) : null
    if (user) return user
    if (Date.now() > giveUpAt) {
      throw new Error('The server is not responding properly. Is the backend running?')
    }
    await new Promise((resolve) => setTimeout(resolve, RETRY_AFTER))
  }
}

export const getDemoInfo = () => request('demo')

export const logInToDemo = () => request('demo/login', { method: 'POST' })
