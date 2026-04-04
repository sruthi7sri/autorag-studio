import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api from '../lib/api'

function Signup() {
  const navigate = useNavigate()
  const [form, setForm] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    password: '',
  })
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
      await api.post('/api/auth/signup/', form)
      navigate('/login', { replace: true, state: { signupSuccess: true, username: form.username } })
    } catch (err) {
      const detail = err?.response?.data?.detail
      setError(detail || 'Signup failed. Check backend auth endpoint and inputs.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#0b1220] px-4 py-10 text-slate-100">
      <div className="mx-auto w-full max-w-md rounded-3xl border border-slate-800/70 bg-slate-950/70 p-8 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)]">
        <p className="text-xs uppercase tracking-[0.3em] text-cyan-200/70">Create Account</p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-white">Sign up for AutoRAG Studio</h1>
        <p className="mt-2 text-sm text-slate-300">Create a platform account, then sign in to access agents.</p>

        <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
          <div>
            <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Username</label>
            <input
              className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-400/60"
              name="username"
              value={form.username}
              onChange={handleChange}
              placeholder="username"
              required
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">First name</label>
              <input
                className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-400/60"
                name="first_name"
                value={form.first_name}
                onChange={handleChange}
                placeholder="First"
              />
            </div>
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Last name</label>
              <input
                className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-400/60"
                name="last_name"
                value={form.last_name}
                onChange={handleChange}
                placeholder="Last"
              />
            </div>
          </div>

          <div>
            <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Email</label>
            <input
              className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-400/60"
              name="email"
              type="email"
              value={form.email}
              onChange={handleChange}
              placeholder="name@example.com"
            />
          </div>

          <div>
            <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Password</label>
            <input
              className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-400/60"
              name="password"
              type="password"
              value={form.password}
              onChange={handleChange}
              placeholder="At least 8 characters"
              minLength={8}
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
            className="w-full rounded-2xl border border-cyan-400/60 bg-cyan-500/10 px-4 py-3 text-xs font-semibold uppercase tracking-[0.3em] text-cyan-100"
            disabled={loading}
          >
            {loading ? 'Creating...' : 'Create Account'}
          </button>
        </form>

        <p className="mt-5 text-sm text-slate-300">
          Already have an account?{' '}
          <Link to="/login" className="text-cyan-200 underline underline-offset-4">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}

export default Signup
