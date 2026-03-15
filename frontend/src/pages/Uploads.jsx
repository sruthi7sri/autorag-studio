import { useEffect, useMemo, useState } from 'react'
import api from '../lib/api'

const statusConfig = {
  uploaded: { label: 'Uploaded', progress: 25, style: 'text-amber-100 border-amber-300/40 bg-amber-500/10' },
  processing: { label: 'Processing', progress: 60, style: 'text-cyan-100 border-cyan-300/40 bg-cyan-500/10' },
  embedded: { label: 'Embedded', progress: 100, style: 'text-emerald-100 border-emerald-300/40 bg-emerald-500/10' },
  failed: { label: 'Failed', progress: 0, style: 'text-rose-100 border-rose-300/40 bg-rose-500/10' },
}

function Uploads() {
  const [agents, setAgents] = useState([])
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [form, setForm] = useState({
    agent_id: '',
    title: '',
    file: null,
  })

  const loadAgents = async () => {
    const response = await api.get('/api/agents/')
    setAgents(response.data)
    if (!form.agent_id && response.data.length > 0) {
      setForm((prev) => ({ ...prev, agent_id: response.data[0].id }))
    }
  }

  const loadDocuments = async () => {
    const response = await api.get('/api/documents/list/')
    setDocuments(response.data)
  }

  const loadData = async () => {
    try {
      await Promise.all([loadAgents(), loadDocuments()])
      setError('')
    } catch (err) {
      setError('Unable to load upload pipeline data.')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    const intervalId = window.setInterval(loadDocuments, 4000)
    return () => window.clearInterval(intervalId)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleInputChange = (event) => {
    const { name, value } = event.target
    setForm((prev) => ({ ...prev, [name]: value }))
  }

  const handleFileChange = (event) => {
    setForm((prev) => ({ ...prev, file: event.target.files?.[0] || null }))
  }

  const handleUpload = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')

    if (!form.agent_id || !form.file) {
      setError('Select an agent and a file before uploading.')
      return
    }

    const payload = new FormData()
    payload.append('agent_id', form.agent_id)
    payload.append('title', form.title || form.file.name)
    payload.append('file', form.file)

    try {
      setUploading(true)
      await api.post('/api/documents/', payload)
      setSuccess('Upload accepted and queued for processing.')
      setForm((prev) => ({ ...prev, title: '', file: null }))
      await loadDocuments()
    } catch (err) {
      const detail = err?.response?.data
      const parsed =
        typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
            ? detail.join(' ')
            : detail?.detail || JSON.stringify(detail || {})
      setError(`Upload failed. ${parsed}`)
      console.error(err)
    } finally {
      setUploading(false)
    }
  }

  const queueStats = useMemo(() => {
    return documents.reduce(
      (acc, doc) => {
        acc.total += 1
        if (doc.status === 'embedded') acc.embedded += 1
        if (doc.status === 'processing') acc.processing += 1
        if (doc.status === 'failed') acc.failed += 1
        return acc
      },
      { total: 0, embedded: 0, processing: 0, failed: 0 },
    )
  }, [documents])

  return (
    <section className="space-y-8">
      <header className="rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)]">
        <p className="text-xs uppercase tracking-[0.3em] text-amber-200/70">Uploads Pipeline</p>
        <h2 className="font-display text-3xl font-semibold text-white">Upload and track ingestion state.</h2>
        <p className="mt-2 text-sm text-slate-300">
          Visibility into upload status, processing progress, and failures is essential for reliable AI data
          pipelines.
        </p>
      </header>

      {error ? (
        <div className="rounded-2xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-100">
          {error}
        </div>
      ) : null}

      {success ? (
        <div className="rounded-2xl border border-emerald-400/40 bg-emerald-500/10 p-4 text-sm text-emerald-100">
          {success}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[1.15fr_0.85fr]">
        <div className="rounded-3xl border border-amber-200/30 bg-gradient-to-br from-amber-200/10 via-transparent to-slate-900/40 p-6">
          <h3 className="font-display text-xl text-white">Upload document</h3>
          <form className="mt-5 space-y-4" onSubmit={handleUpload}>
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Agent</label>
              <select
                className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-amber-300/70"
                name="agent_id"
                value={form.agent_id}
                onChange={handleInputChange}
                required
              >
                {agents.length === 0 ? <option value="">No agents available</option> : null}
                {agents.map((agent) => (
                  <option key={agent.id} value={agent.id}>
                    {agent.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Title</label>
              <input
                className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-amber-300/70"
                name="title"
                value={form.title}
                onChange={handleInputChange}
                placeholder="Q1 policy handbook"
              />
            </div>
            <div>
              <label className="text-xs uppercase tracking-[0.2em] text-slate-400">File (PDF/TXT)</label>
              <input
                className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white"
                type="file"
                accept=".pdf,.txt,text/plain,application/pdf"
                onChange={handleFileChange}
                required
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-2xl border border-amber-300/70 bg-amber-400/10 px-4 py-3 text-xs font-semibold uppercase tracking-[0.25em] text-amber-100"
              disabled={uploading || loading}
            >
              {uploading ? 'Uploading...' : 'Upload and queue'}
            </button>
          </form>
        </div>

        <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
          <h3 className="font-display text-xl text-white">Pipeline health</h3>
          <div className="mt-5 space-y-3 text-sm text-slate-300">
            <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4">
              Total documents: <span className="font-semibold text-white">{queueStats.total}</span>
            </div>
            <div className="rounded-2xl border border-cyan-400/30 bg-cyan-500/10 p-4">
              Processing: <span className="font-semibold text-cyan-100">{queueStats.processing}</span>
            </div>
            <div className="rounded-2xl border border-emerald-400/30 bg-emerald-500/10 p-4">
              Embedded: <span className="font-semibold text-emerald-100">{queueStats.embedded}</span>
            </div>
            <div className="rounded-2xl border border-rose-400/30 bg-rose-500/10 p-4">
              Failed: <span className="font-semibold text-rose-100">{queueStats.failed}</span>
            </div>
          </div>
        </div>
      </div>

      <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-xl text-white">Recent documents</h3>
          <button
            type="button"
            onClick={loadDocuments}
            className="rounded-xl border border-slate-700/80 bg-slate-900/50 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200"
          >
            Refresh
          </button>
        </div>

        {loading ? (
          <div className="mt-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
            Loading documents...
          </div>
        ) : null}

        {!loading && documents.length === 0 ? (
          <div className="mt-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
            No uploaded documents yet.
          </div>
        ) : null}

        <div className="mt-4 space-y-4">
          {documents.map((doc) => {
            const cfg = statusConfig[doc.status] || statusConfig.uploaded
            return (
              <div key={doc.id} className="rounded-2xl border border-slate-800/70 bg-slate-900/45 p-4">
                <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                  <div>
                    <p className="font-semibold text-white">{doc.title || doc.id}</p>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">
                      {new Date(doc.created_at).toLocaleString()}
                    </p>
                  </div>
                  <span className={`rounded-full border px-3 py-1 text-xs uppercase tracking-[0.2em] ${cfg.style}`}>
                    {cfg.label}
                  </span>
                </div>

                <div className="mt-3 h-2 rounded-full bg-slate-800">
                  <div
                    className="h-2 rounded-full bg-amber-300"
                    style={{ width: `${cfg.progress}%` }}
                  />
                </div>

                {doc.processing_error ? (
                  <p className="mt-3 rounded-xl border border-rose-400/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-100">
                    {doc.processing_error}
                  </p>
                ) : null}
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}

export default Uploads
