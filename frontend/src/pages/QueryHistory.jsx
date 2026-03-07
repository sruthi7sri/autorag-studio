import { useEffect, useState } from 'react'
import api from '../lib/api'

function QueryHistory() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const loadHistory = async () => {
      try {
        const response = await api.get('/api/queries/history/?limit=25')
        setItems(response.data)
      } catch (err) {
        setError('Unable to load query history.')
        console.error(err)
      } finally {
        setLoading(false)
      }
    }

    loadHistory()
  }, [])

  return (
    <section className="space-y-8">
      <header className="rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)] animate-fade-up">
        <p className="text-xs uppercase tracking-[0.3em] text-cyan-200/70">
          Query History
        </p>
        <h2 className="font-display text-3xl font-semibold text-white">
          Transparent execution timeline.
        </h2>
        <p className="mt-2 text-sm text-slate-300">
          Showing recent queries, timestamps, and success status. Visibility into
          query traces improves trust in AI outputs.
        </p>
      </header>

      {loading ? (
        <div className="rounded-2xl border border-slate-800/70 bg-slate-950/50 p-6 text-sm text-slate-300">
          Loading query history...
        </div>
      ) : null}

      {error ? (
        <div className="rounded-2xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-100">
          {error}
        </div>
      ) : null}

      {!loading && !error ? (
        <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
          <div className="grid grid-cols-[1.2fr_0.8fr_0.6fr] gap-4 border-b border-slate-800/70 pb-3 text-xs uppercase tracking-[0.3em] text-slate-500">
            <span>Query</span>
            <span>Timestamp</span>
            <span>Status</span>
          </div>
          <div className="mt-4 space-y-3">
            {items.length === 0 ? (
              <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
                No queries recorded yet.
              </div>
            ) : (
              items.map((item) => (
                <div
                  key={item.id}
                  className="grid grid-cols-[1.2fr_0.8fr_0.6fr] gap-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm"
                >
                  <div>
                    <p className="font-medium text-white">{item.query_text}</p>
                    <p className="mt-1 text-xs text-slate-400">Agent: {item.agent_name}</p>
                  </div>
                  <div className="text-slate-300">{new Date(item.created_at).toLocaleString()}</div>
                  <div>
                    <span
                      className={`rounded-full border px-3 py-1 text-xs uppercase tracking-[0.2em] ${
                        item.success
                          ? 'border-emerald-400/40 bg-emerald-500/10 text-emerald-100'
                          : 'border-rose-400/40 bg-rose-500/10 text-rose-100'
                      }`}
                    >
                      {item.success ? 'Success' : 'Failed'}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      ) : null}
    </section>
  )
}

export default QueryHistory
