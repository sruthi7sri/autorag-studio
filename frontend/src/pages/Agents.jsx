import { useEffect, useState } from 'react'
import api from '../lib/api'

function Agents() {
  const [agents, setAgents] = useState([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [statusMessage, setStatusMessage] = useState('')
  const [form, setForm] = useState({
    name: '',
    description: '',
    visibility: 'private',
  })
  const [saving, setSaving] = useState(false)
  const [rotatingId, setRotatingId] = useState('')
  const [rebuildingId, setRebuildingId] = useState('')
  const [rebuildNotice, setRebuildNotice] = useState(null)
  const [oneTimeKey, setOneTimeKey] = useState(null)

  const loadAgents = async ({ silent = false } = {}) => {
    if (silent) {
      setRefreshing(true)
      setStatusMessage('Refreshing agents and latest embedding status...')
    } else {
      setLoading(true)
    }

    try {
      const response = await api.get('/api/agents/')
      setAgents(response.data)
      setError('')
      if (silent) {
        setStatusMessage('Agents list refreshed.')
      }
    } catch (err) {
      setError('Unable to load agents. Verify JWT login and backend availability.')
      console.error(err)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    loadAgents()
  }, [])

  const handleChange = (event) => {
    const { name, value } = event.target
    setForm((prev) => ({ ...prev, [name]: value }))
  }

  const handleCreate = async (event) => {
    event.preventDefault()
    if (!form.name.trim()) return

    setSaving(true)
    setError('')
    setStatusMessage('Creating agent and generating one-time key...')

    try {
      const createRes = await api.post('/api/agents/', {
        name: form.name.trim(),
        description: form.description.trim(),
        visibility: form.visibility,
      })

      const newAgent = createRes.data
      const keyRes = await api.post(`/api/agents/${newAgent.id}/generate-api-key/`)

      setOneTimeKey({
        key: keyRes.data.api_key,
        agentName: newAgent.name,
        source: 'created',
      })

      setForm({
        name: '',
        description: '',
        visibility: 'private',
      })
      await loadAgents({ silent: true })
      setStatusMessage(`Agent ${newAgent.name} created.`)
    } catch (err) {
      setError('Agent creation failed. Check backend auth and API health.')
      setStatusMessage('')
      console.error(err)
    } finally {
      setSaving(false)
    }
  }

  const handleRotate = async (agent) => {
    setRotatingId(agent.id)
    setError('')
    setStatusMessage(`Regenerating API key for ${agent.name}...`)

    try {
      const response = await api.post(`/api/agents/${agent.id}/rotate-api-key/`)
      setOneTimeKey({
        key: response.data.api_key,
        agentName: agent.name,
        source: 'rotated',
      })
      setStatusMessage(`API key regenerated for ${agent.name}.`)
    } catch (err) {
      setError(`Failed to rotate API key for ${agent.name}.`)
      setStatusMessage('')
      console.error(err)
    } finally {
      setRotatingId('')
    }
  }

  const handleRefreshKnowledge = async (agent) => {
    setRebuildingId(agent.id)
    setRebuildNotice(null)
    setError('')
    setStatusMessage(`Refreshing embeddings for ${agent.name}...`)

    try {
      const response = await api.post(`/api/agents/${agent.id}/rebuild-embeddings/`, {
        trigger_source: 'manual',
      })
      setRebuildNotice({
        type: 'success',
        message: `Knowledge refreshed for ${agent.name}. ${response.data.embedding_count} embeddings rebuilt.`,
      })
      await loadAgents({ silent: true })
    } catch (err) {
      const detail = err?.response?.data?.detail
      setRebuildNotice({
        type: 'error',
        message: detail || `Failed to refresh knowledge for ${agent.name}.`,
      })
      setStatusMessage('')
      console.error(err)
    } finally {
      setRebuildingId('')
    }
  }

  return (
    <section className="space-y-8">
      <header className="rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)]">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-200/70">Agents Console</p>
        <h2 className="font-display text-3xl font-semibold text-white">Create and manage agents.</h2>
        <p className="mt-2 text-sm text-slate-300">
          Frontend state maps directly to backend agent records. Each row here is one persisted,
          owner-scoped backend agent.
        </p>
      </header>

      {statusMessage ? (
        <div className="rounded-2xl border border-sky-300/40 bg-sky-500/10 p-4 text-sm text-sky-100">
          {statusMessage}
        </div>
      ) : null}

      {oneTimeKey ? (
        <div className="rounded-3xl border border-amber-400/40 bg-amber-500/10 p-5 text-amber-100">
          <p className="text-xs uppercase tracking-[0.25em] text-amber-200/80">One-time API key</p>
          <p className="mt-2 text-sm">
            Key {oneTimeKey.source === 'created' ? 'created' : 'rotated'} for{' '}
            <span className="font-semibold">{oneTimeKey.agentName}</span>. Copy now - it will not be shown
            again by the backend.
          </p>
          <code className="mt-3 block overflow-x-auto rounded-xl border border-amber-300/30 bg-slate-950/70 p-3 text-xs text-amber-100">
            {oneTimeKey.key}
          </code>
          <button
            type="button"
            onClick={() => setOneTimeKey(null)}
            className="mt-3 rounded-xl border border-amber-300/40 bg-amber-500/10 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em]"
          >
            Dismiss
          </button>
        </div>
      ) : null}

      <div className="rounded-2xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-100">
        API keys should be shown once, copied to a secure secret manager, and never logged, stored in
        localStorage, committed, or shown in screenshots.
      </div>

      {error ? (
        <div className="rounded-2xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-100">
          {error}
        </div>
      ) : null}

      {rebuildNotice ? (
        <div
          className={`rounded-2xl p-4 text-sm ${
            rebuildNotice.type === 'success'
              ? 'border border-emerald-400/40 bg-emerald-500/10 text-emerald-100'
              : 'border border-rose-400/40 bg-rose-500/10 text-rose-100'
          }`}
        >
          {rebuildNotice.message}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[1.05fr_0.95fr]">
        <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
          <h3 className="font-display text-xl text-white">Create agent</h3>
          <form className="mt-5 space-y-4" onSubmit={handleCreate}>
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Name</label>
              <input
                className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-emerald-400/60"
                name="name"
                value={form.name}
                onChange={handleChange}
                placeholder="retriever-alpha"
                required
              />
            </div>
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Description</label>
              <textarea
                className="mt-2 min-h-[100px] w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-emerald-400/60"
                name="description"
                value={form.description}
                onChange={handleChange}
                placeholder="Document retrieval and ranking agent."
              />
            </div>
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Visibility</label>
              <select
                className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-emerald-400/60"
                name="visibility"
                value={form.visibility}
                onChange={handleChange}
              >
                <option value="private">Private</option>
                <option value="team">Team</option>
                <option value="org">Org</option>
              </select>
            </div>
            <button
              type="submit"
              className="w-full rounded-2xl border border-emerald-400/60 bg-emerald-500/10 px-4 py-3 text-xs font-semibold uppercase tracking-[0.3em] text-emerald-100 disabled:opacity-70"
              disabled={saving}
            >
              {saving ? 'Saving...' : 'Create Agent'}
            </button>
          </form>
        </div>

        <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-xl text-white">Your agents</h3>
            <button
              type="button"
              onClick={() => loadAgents({ silent: true })}
              className="rounded-xl border border-slate-700/80 bg-slate-900/50 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200 disabled:opacity-70"
              disabled={refreshing || loading}
            >
              {refreshing ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>

          {loading ? (
            <div className="mt-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
              Loading agents and latest state...
            </div>
          ) : null}

          {!loading && agents.length === 0 ? (
            <div className="mt-4 rounded-2xl border border-dashed border-slate-700/70 bg-slate-900/40 p-4 text-sm text-slate-300">
              No agents yet. Create one from the form and then generate a one-time key for runtime queries.
            </div>
          ) : null}

          <div className="mt-4 space-y-3">
            {agents.map((agent) => (
              <div
                key={agent.id}
                className="rounded-2xl border border-slate-800/70 bg-slate-900/50 p-4"
              >
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-white">{agent.name}</p>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">
                      {agent.visibility} • {agent.is_active ? 'active' : 'inactive'}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRotate(agent)}
                    className="rounded-xl border border-cyan-400/60 bg-cyan-500/10 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-cyan-100 disabled:opacity-70"
                    disabled={rotatingId === agent.id}
                  >
                    {rotatingId === agent.id ? 'Rotating...' : 'Regenerate key'}
                  </button>
                </div>
                {agent.description ? (
                  <p className="mt-2 text-sm text-slate-300">{agent.description}</p>
                ) : (
                  <p className="mt-2 text-sm text-slate-500">No description provided.</p>
                )}
                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    onClick={() => handleRefreshKnowledge(agent)}
                    className="rounded-xl border border-amber-400/60 bg-amber-500/10 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-amber-100 disabled:opacity-70"
                    disabled={rebuildingId === agent.id}
                  >
                    {rebuildingId === agent.id ? 'Refreshing...' : 'Refresh Knowledge'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}

export default Agents
