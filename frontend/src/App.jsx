import { BrowserRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import Agents from './pages/Agents'
import Uploads from './pages/Uploads'
import Chat from './pages/Chat'
import QueryHistory from './pages/QueryHistory'
import Metrics from './pages/Metrics'
import Login from './pages/Login'
import Signup from './pages/Signup'
import { clearAccessToken, isAuthenticated } from './lib/auth'

const navItems = [
  { label: 'Agents', path: '/agents', meta: 'Orchestration & tools' },
  { label: 'Uploads', path: '/uploads', meta: 'Data ingestion' },
  { label: 'History', path: '/queries', meta: 'Trace transparency' },
  { label: 'Chat', path: '/chat', meta: 'Operator console' },
  { label: 'Metrics', path: '/metrics', meta: 'Usage & quality' },
]

function ProtectedRoute({ children }) {
  if (!isAuthenticated()) {
    return <Navigate to="/login" replace />
  }
  return children
}

function DashboardLayout({ children }) {
  const handleLogout = () => {
    clearAccessToken()
    window.location.href = '/login'
  }

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#0b1220] text-slate-100">
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute -left-24 top-10 h-72 w-72 rounded-full bg-emerald-400/20 blur-3xl animate-float-slow" />
        <div className="absolute -right-24 top-40 h-72 w-72 rounded-full bg-cyan-400/10 blur-3xl animate-float-slow" />
        <div className="absolute bottom-0 left-1/3 h-96 w-96 rounded-full bg-amber-300/10 blur-[140px]" />
      </div>

      <div className="relative mx-auto flex min-h-screen max-w-7xl flex-col gap-6 px-4 py-6 md:flex-row md:gap-8">
        <aside className="w-full rounded-3xl border border-slate-800/60 bg-slate-950/60 p-6 shadow-[0_20px_80px_-40px_rgba(15,23,42,0.9)] backdrop-blur md:w-64">
          <div className="mb-8">
            <p className="text-xs uppercase tracking-[0.3em] text-emerald-200/70">
              Internal Platform
            </p>
            <h1 className="font-display text-2xl font-semibold text-white">
              AutoRAG Studio
            </h1>
            <p className="mt-2 text-sm text-slate-300">
              Observe, route, and refine AI systems in one place.
            </p>
          </div>

          <nav className="space-y-3">
            {navItems.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  `group flex items-center justify-between rounded-2xl border px-4 py-3 text-sm transition ${
                    isActive
                      ? 'border-emerald-400/60 bg-emerald-500/10 text-emerald-100'
                      : 'border-slate-800/70 bg-slate-900/40 text-slate-300 hover:border-slate-600/80 hover:text-white'
                  }`
                }
              >
                <span className="font-medium">{item.label}</span>
                <span className="text-[11px] text-slate-400 group-hover:text-slate-200">
                  {item.meta}
                </span>
              </NavLink>
            ))}
          </nav>

          <button
            type="button"
            onClick={handleLogout}
            className="mt-6 w-full rounded-2xl border border-slate-700/80 bg-slate-900/40 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200 hover:border-slate-500"
          >
            Logout
          </button>
        </aside>

        <main className="flex-1">{children}</main>
      </div>
    </div>
  )
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route
          path="/*"
          element={
            <ProtectedRoute>
              <DashboardLayout>
                <Routes>
                  <Route path="/" element={<Navigate to="/agents" replace />} />
                  <Route path="/agents" element={<Agents />} />
                  <Route path="/uploads" element={<Uploads />} />
                  <Route path="/queries" element={<QueryHistory />} />
                  <Route path="/chat" element={<Chat />} />
                  <Route path="/metrics" element={<Metrics />} />
                </Routes>
              </DashboardLayout>
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  )
}

export default App
