import { useEffect, useMemo, useState } from 'react'
import api from '../lib/api'

function Metrics() {
  const [payload, setPayload] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadMetrics = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await api.get('/api/metrics/agents/')
      setPayload(response.data)
    } catch (err) {
      setError('Unable to load metrics dashboard data.')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadMetrics()
  }, [])

  const aggregate = useMemo(() => {
    const agents = payload?.agents || []
    const totalQueries = agents.reduce((sum, item) => sum + (item.total_queries || 0), 0)
    const weightedLatency = agents.reduce(
      (sum, item) => sum + (item.average_latency_ms || 0) * (item.total_queries || 0),
      0,
    )
    const avgLatency = totalQueries > 0 ? weightedLatency / totalQueries : 0
    const thumbsUp = agents.reduce((sum, item) => sum + (item.feedback_counts?.thumbs_up || 0), 0)
    const thumbsDown = agents.reduce((sum, item) => sum + (item.feedback_counts?.thumbs_down || 0), 0)
    return {
      totalQueries,
      avgLatency,
      thumbsUp,
      thumbsDown,
    }
  }, [payload])

  return (
    <section className="space-y-8">
      <header className="rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)] animate-fade-up">
        <p className="text-xs uppercase tracking-[0.3em] text-cyan-200/70">Metrics Dashboard</p>
        <h2 className="font-display text-3xl font-semibold text-white">Operational confidence for RAG.</h2>
        <p className="mt-2 text-sm text-slate-300">
          Dashboards increase product credibility by making quality, performance, and refresh behavior
          visible to operators instead of hidden behind one-off demos.
        </p>
      </header>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-slate-800/70 bg-slate-950/50 p-5">
          <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Query count</p>
          <p className="mt-2 text-3xl font-semibold text-white">{aggregate.totalQueries}</p>
        </div>
        <div className="rounded-2xl border border-slate-800/70 bg-slate-950/50 p-5">
          <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Average latency</p>
          <p className="mt-2 text-3xl font-semibold text-white">{aggregate.avgLatency.toFixed(1)} ms</p>
        </div>
        <div className="rounded-2xl border border-slate-800/70 bg-slate-950/50 p-5">
          <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Refresh status</p>
          <p className="mt-2 text-3xl font-semibold text-white">
            {(payload?.summary?.total_rebuilds || 0) > 0 ? 'Observed' : 'Pending'}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {payload?.summary?.total_rebuilds || 0} total rebuild events
          </p>
        </div>
        <div className="rounded-2xl border border-slate-800/70 bg-slate-950/50 p-5">
          <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Positive vs negative</p>
          <p className="mt-2 text-3xl font-semibold text-white">
            {aggregate.thumbsUp} / {aggregate.thumbsDown}
          </p>
        </div>
      </div>

      <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
        <div className="flex items-center justify-between gap-3">
          <h3 className="font-display text-xl text-white">Per-agent metrics</h3>
          <button
            type="button"
            onClick={loadMetrics}
            className="rounded-xl border border-slate-700/80 bg-slate-900/40 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200"
          >
            Refresh
          </button>
        </div>

        {loading ? (
          <div className="mt-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
            Loading dashboard metrics...
          </div>
        ) : null}

        {error ? (
          <div className="mt-4 rounded-2xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-100">
            {error}
          </div>
        ) : null}

        {!loading && !error ? (
          <div className="mt-4 space-y-3">
            {(payload?.agents || []).length === 0 ? (
              <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
                No agent activity yet.
              </div>
            ) : (
              (payload?.agents || []).map((item) => (
                <div
                  key={item.agent_id}
                  className="grid gap-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 md:grid-cols-5"
                >
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Agent</p>
                    <p className="mt-1 text-sm font-medium text-white">{item.agent_name}</p>
                  </div>
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Queries</p>
                    <p className="mt-1 text-sm text-slate-200">{item.total_queries}</p>
                  </div>
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Avg latency</p>
                    <p className="mt-1 text-sm text-slate-200">{item.average_latency_ms} ms</p>
                  </div>
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Rebuilds</p>
                    <p className="mt-1 text-sm text-slate-200">{item.rebuild_count}</p>
                  </div>
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Feedback</p>
                    <p className="mt-1 text-sm text-slate-200">
                      +{item.feedback_counts?.thumbs_up || 0} / -{item.feedback_counts?.thumbs_down || 0}
                    </p>
                  </div>
                </div>
              ))
            )}
          </div>
        ) : null}
      </div>

      <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
        <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Why observability matters</p>
        <p className="mt-3 text-sm leading-7 text-slate-300">
          {payload?.why_observability ||
            'Observability is essential for AI products because quality issues often come from retrieval freshness, latency, and user satisfaction trends, not just model output quality.'}
        </p>
      </div>
    </section>
  )
}

export default Metrics
