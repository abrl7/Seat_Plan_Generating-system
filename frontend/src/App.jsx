import { useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation, useNavigate, useNavigationType } from 'react-router'
import { getDemoInfo, getMe, logOut, setLoggedOutHandler } from './api.js'
import { STRUCTURE_LEVELS, VENUE_LEVELS } from './levels.js'
import Loading from './components/Loading.jsx'
import Reminders from './components/Reminders.jsx'
import StudentList from './components/StudentList.jsx'
import AdminAccounts from './pages/AdminAccounts.jsx'
import ChangePassword from './pages/ChangePassword.jsx'
import ExamDay from './pages/ExamDay.jsx'
import Exams from './pages/Exams.jsx'
import Explorer from './pages/Explorer.jsx'
import Login from './pages/Login.jsx'
import PaperStudents from './pages/PaperStudents.jsx'
import PlanRoom from './pages/PlanRoom.jsx'
import PrintPlan from './pages/PrintPlan.jsx'
import RoomLayout from './pages/RoomLayout.jsx'
import SeatEmails from './pages/SeatEmails.jsx'
import SectionStudents from './pages/SectionStudents.jsx'
import { UserContext } from './useUser.js'

export default function App() {
  const [user, setUser] = useState(undefined) // undefined: not known yet, null: logged out
  const [isDemo, setIsDemo] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const navigationType = useNavigationType()

  // A new page starts at the top. After the browser's own back button (POP), the
  // browser decides, because it remembers where you were.
  useEffect(() => {
    if (navigationType !== 'POP') window.scrollTo(0, 0)
  }, [pathname, navigationType])

  useEffect(() => {
    setLoggedOutHandler(() => setUser(null))
    // First the login, because it waits until the server has started.
    getMe()
      .then(async (me) => {
        const { is_demo } = await getDemoInfo()
        setIsDemo(is_demo)
        setUser(me)
      })
      .catch((problem) => setError(problem.message))
  }, [])

  async function handleLogOut() {
    try {
      await logOut()
      setUser(null)
      navigate('/')
    } catch (problem) {
      setError(problem.message)
    }
  }

  if (user === undefined) {
    return <main>{error ? <p className="error">{error}</p> : <Loading />}</main>
  }

  // The address stays the same, so after login you land on the page you wanted.
  if (user === null) return <Login isDemo={isDemo} onLogin={setUser} />

  const isSuperAdmin = user.role === 'super_admin'
  const passwordPage = (
    <ChangePassword
      isTemporary={user.must_change_password}
      onChanged={() => setUser({ ...user, must_change_password: false })}
    />
  )

  // Hiding pages here only keeps things tidy. The backend does the real checks.
  return (
    <UserContext value={user}>
      <div className="app">
        <header className="menu">
          <strong>Exam seat plans</strong>
          {!user.must_change_password && (
            <nav aria-label="Main">
              <NavLink to="/exams">Exams</NavLink>
              <NavLink to="/students">Students</NavLink>
              <NavLink to="/buildings">Buildings</NavLink>
              <NavLink to="/structure">Structure</NavLink>
              {isSuperAdmin && <NavLink to="/admins">Admins</NavLink>}
              {!isDemo && <NavLink to="/password">Password</NavLink>}
            </nav>
          )}
          <div className="who">
            <span>{user.full_name}</span>
            <button onClick={handleLogOut}>Log out</button>
          </div>
        </header>
        <main>
          {isDemo && (
            <p className="demo-note no-print">
              Demo with made-up data. Everyone can see your changes, so don&apos;t enter
              real people. The data resets every day.
            </p>
          )}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {!user.must_change_password && <Reminders />}
          {user.must_change_password ? (
            passwordPage
          ) : (
            <Routes>
              <Route
                path="/structure/*"
                element={
                  <Explorer
                    basePath="/structure"
                    levels={STRUCTURE_LEVELS}
                    Detail={SectionStudents}
                  />
                }
              />
              <Route path="/exams/days/:dayId/rooms/:roomId" element={<PlanRoom />} />
              <Route path="/exams/days/:dayId/print/:kind" element={<PrintPlan />} />
              <Route path="/exams/days/:dayId/emails" element={<SeatEmails />} />
              <Route path="/exams/days/:dayId" element={<ExamDay />} />
              <Route path="/exams/papers/:paperId" element={<PaperStudents />} />
              <Route path="/exams/*" element={<Exams />} />
              <Route path="/students" element={<StudentList />} />
              <Route
                path="/buildings/*"
                element={
                  <Explorer
                    basePath="/buildings"
                    levels={VENUE_LEVELS}
                    Detail={RoomLayout}
                  />
                }
              />
              {isSuperAdmin && (
                <Route
                  path="/admins"
                  element={<AdminAccounts onOwnAccountChanged={setUser} />}
                />
              )}
              <Route path="/password" element={passwordPage} />
              <Route path="*" element={<Navigate to="/exams" replace />} />
            </Routes>
          )}
        </main>
      </div>
    </UserContext>
  )
}
