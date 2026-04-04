import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import api from '../lib/api'
import { setAccessToken } from '../lib/auth'

function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleChange = (event) => {
    const { name, value } = event.target
    setForm((prev) => ({ ...prev, [name]: value }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response = await api.post('/api/auth/login/', {
        username: form.username,
        password: form.password,
      })

      const token = response.data?.access
      if (!token) {
        throw new Error('Missing access token in login response.')
      }

      setAccessToken(token)
      navigate('/agents', { replace: true })
    } catch (err) {
      const detail = err?.response?.data?.detail
      setError(detail || 'Login failed. Check credentials or backend auth endpoint.')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#0b1220] px-4 py-10 text-slate-100">
      <div className="mx-auto w-full max-w-md rounded-3xl border border-slate-800/70 bg-slate-950/70 p-8 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)]">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-200/70">
          Secure Access
        </p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-white">
          Sign in to AutoRAG Studio
        </h1>
        <p className="mt-2 text-sm text-slate-300">
          Use platform credentials to access protected agent operations.
        </p>

        {location.state?.signupSuccess ? (
          <div className="mt-4 rounded-2xl border border-emerald-400/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-100">
            Account created for <span className="font-semibold">{location.state?.username}</span>. Sign in below.
          </div>
        ) : null}

        <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
          <div>
            <label className="text-xs uppercase tracking-[0.2em] text-slate-400">
              Username
            </label>
            <input
              className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-emerald-400/60"
              name="username"
              placeholder="username"
              value={form.username}
              onChange={handleChange}
              required
            />
          </div>

          <div>
            <label className="text-xs uppercase tracking-[0.2em] text-slate-400">
              Password
            </label>
            <input
              className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-emerald-400/60"
              name="password"
              type="password"
              placeholder="••••••••"
              value={form.password}
              onChange={handleChange}
              required
            />
          </div>

          {error ? (
            <div className="rounded-2xl border border-rose-400/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-100">
              {error}
            </div>
          ) : null}

          <button
            type="submit"
            className="w-full rounded-2xl border border-emerald-400/60 bg-emerald-500/10 px-4 py-3 text-xs font-semibold uppercase tracking-[0.3em] text-emerald-100"
            disabled={loading}
          >
            {loading ? 'Signing in...' : 'Sign in'}
          </button>
        </form>

        <div className="mt-5 space-y-2 text-sm text-slate-300">
          <p>
            Don&apos;t have an account?{' '}
            <Link to="/signup" className="text-cyan-200 underline underline-offset-4">
              Create one
            </Link>
          </p>
          <p className="text-xs text-slate-400">
            Auth API: <span className="font-mono">{import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}</span>
          </p>
        </div>
      </div>
    </div>
  )
}

export default Login
