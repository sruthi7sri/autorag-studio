import { startTransition, useEffect, useMemo, useState } from 'react'
import api from '../lib/api'

function truncateText(value, maxLength = 260) {
  const normalized = String(value || '').replace(/\s+/g, ' ').trim()
  if (!normalized) {
    return ''
  }
  if (normalized.length <= maxLength) {
    return normalized
  }
  return `${normalized.slice(0, maxLength - 1)}...`
}

function buildConversationalQuery(query, turns, maxTurns = 4) {
  const recentTurns = turns
    .filter((turn) => !turn.pending && (turn.role === 'user' || turn.role === 'assistant'))
    .slice(-maxTurns * 2)

  if (!recentTurns.length) {
    return query
  }

  const history = recentTurns
    .map((turn) => `${turn.role === 'user' ? 'User' : 'Assistant'}: ${turn.text}`)
    .join('\n')

  return `Conversation so far:\n${history}\n\nLatest user question:\n${query}`
}

function Chat() {
  const [agents, setAgents] = useState([])
  const [documents, setDocuments] = useState([])
  const [loadingAgents, setLoadingAgents] = useState(true)
  const [loadingDocuments, setLoadingDocuments] = useState(true)
  const [refreshingContext, setRefreshingContext] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [contextError, setContextError] = useState('')
  const [processingMessage, setProcessingMessage] = useState('')
  const [sessionRuns, setSessionRuns] = useState([])
  const [conversationTurns, setConversationTurns] = useState([])
  const [activeRun, setActiveRun] = useState(null)
  const [feedbackState, setFeedbackState] = useState({})
  const [form, setForm] = useState({
    agentId: '',
    apiKey: '',
    query: '',
    topK: 4,
    model: 'llama3.2',
  })

  const loadAgents = async ({ silent = false } = {}) => {
    if (!silent) {
      setLoadingAgents(true)
    }

    try {
      const response = await api.get('/api/agents/')
      setAgents(response.data)
      setForm((prev) => {
        const nextAgentId =
          prev.agentId && response.data.some((agent) => agent.id === prev.agentId)
            ? prev.agentId
            : response.data[0]?.id || ''
        return {
          ...prev,
          agentId: nextAgentId,
        }
      })
      setContextError('')
    } catch (err) {
      setContextError('Unable to load agents for the chat console.')
      console.error(err)
    } finally {
      setLoadingAgents(false)
    }
  }

  const loadDocuments = async ({ silent = false } = {}) => {
    if (!silent) {
      setLoadingDocuments(true)
    }

    try {
      const response = await api.get('/api/documents/list/')
      setDocuments(response.data)
    } catch (err) {
      setContextError('Unable to load document metadata for source attribution.')
      console.error(err)
    } finally {
      setLoadingDocuments(false)
    }
  }

  useEffect(() => {
    const initialize = async () => {
      await Promise.all([loadAgents(), loadDocuments()])
    }
    initialize()
  }, [])

  const refreshContext = async () => {
    setRefreshingContext(true)
    setProcessingMessage('Refreshing agents and document metadata...')
    await Promise.all([loadAgents({ silent: true }), loadDocuments({ silent: true })])
    setRefreshingContext(false)
    setProcessingMessage('Context refreshed. You can submit a new grounded query.')
  }

  const handleChange = (event) => {
    const { name, value } = event.target
    if (name === 'agentId' && value !== form.agentId) {
      setConversationTurns([])
      setActiveRun(null)
      setProcessingMessage('Agent switched. Conversation context was reset.')
    }
    setForm((prev) => ({ ...prev, [name]: value }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')

    if (!form.agentId) {
      setError('Create or select an agent before running a query.')
      return
    }

    if (!form.apiKey.trim()) {
      setError('Paste an agent API key before sending a runtime query.')
      return
    }

    if (!form.query.trim()) {
      setError('Enter a user query to build a RAG prompt and request an answer.')
      return
    }

    const userQuery = form.query.trim()
    const userTurnId = `user-${Date.now()}`
    const pendingTurnId = `assistant-pending-${Date.now()}`
    const contextualQuery = buildConversationalQuery(userQuery, conversationTurns)

    setConversationTurns((prev) => [
      ...prev,
      { id: userTurnId, role: 'user', text: userQuery, createdAt: new Date().toISOString() },
      {
        id: pendingTurnId,
        role: 'assistant',
        text: 'Thinking...',
        pending: true,
        createdAt: new Date().toISOString(),
      },
    ])
    setSubmitting(true)
    setProcessingMessage('Running retrieval and generation. This can take several seconds...')

    try {
      const response = await api.post(
        '/api/query/',
        {
          query: contextualQuery,
          top_k: Number(form.topK),
          model: form.model.trim() || undefined,
        },
        {
          timeout: 120000,
          headers: {
            'X-Agent-Key': form.apiKey.trim(),
          },
        },
      )

      const run = {
        id: response?.data?.query_log_id || `${Date.now()}`,
        createdAt: new Date().toISOString(),
        request: {
          agentId: form.agentId,
          query: userQuery,
          contextualQuery,
        },
        response: response.data,
      }

      setActiveRun(run)
      startTransition(() => {
        setSessionRuns((prev) => [run, ...prev].slice(0, 6))
      })
      setConversationTurns((prev) =>
        prev.map((turn) =>
          turn.id === pendingTurnId
            ? {
                ...turn,
                text: response?.data?.result?.answer || 'No answer returned.',
                pending: false,
                runId: run.id,
              }
            : turn,
        ),
      )
      setForm((prev) => ({ ...prev, query: '' }))

      const resultStatus = response?.data?.result?.status
      if (resultStatus === 'no_context') {
        setProcessingMessage('No retrieval evidence was found. Upload documents or refresh embeddings and retry.')
      } else if (resultStatus === 'degraded') {
        setProcessingMessage('Context retrieved, but generation failed. Check the local LLM service and retry.')
      } else {
        const count = response?.data?.result?.retrieval_count ?? 0
        setProcessingMessage(`Query completed with ${count} retrieved chunk${count === 1 ? '' : 's'}.`)
      }
    } catch (err) {
      if (err?.code === 'ECONNABORTED') {
        setConversationTurns((prev) =>
          prev.map((turn) =>
            turn.id === pendingTurnId
              ? {
                  ...turn,
                  text: 'The request timed out before the model responded. Please retry.',
                  pending: false,
                }
              : turn,
          ),
        )
        setError(
          'Query timed out while waiting for retrieval/model response. Retry, reduce query size, or verify Ollama is responsive.',
        )
        setProcessingMessage('')
        console.error(err)
        return
      }
      const detail = err?.response?.data?.detail || err?.response?.data?.error
      setConversationTurns((prev) =>
        prev.map((turn) =>
          turn.id === pendingTurnId
            ? {
                ...turn,
                text: detail || 'Query failed. Please retry after checking services.',
                pending: false,
              }
            : turn,
        ),
      )
      setError(detail || 'Query failed. Check runtime service availability and the pasted agent key.')
      setProcessingMessage('')
      console.error(err)
    } finally {
      setSubmitting(false)
    }
  }

  const selectedAgent = agents.find((agent) => agent.id === form.agentId)
  const result = activeRun?.response?.result
  const runtimeAgent = activeRun?.response?.agent
  const prompt = result?.prompt
  const generation = result?.generation
  const retrievalDebug = result?.retrieval_debug
  const latency = result?.latency
  const sourceChunks = retrievalDebug?.chunks || result?.retrieved_chunks || []
  const queryLogId = activeRun?.response?.query_log_id
  const activeFeedback = queryLogId ? feedbackState[queryLogId] || {} : null
  const hasMismatch =
    Boolean(runtimeAgent?.id) && Boolean(form.agentId) && runtimeAgent.id !== form.agentId
  const displayAgentName = hasMismatch
    ? selectedAgent?.name || 'Awaiting first run'
    : runtimeAgent?.name || selectedAgent?.name || 'Awaiting first run'

  const documentTitleById = useMemo(
    () => new Map(documents.map((doc) => [doc.id, doc.title || `Document ${doc.id}`])),
    [documents],
  )

  const updateFeedbackState = (updates) => {
    if (!queryLogId) {
      return
    }
    setFeedbackState((prev) => ({
      ...prev,
      [queryLogId]: {
        ...(prev[queryLogId] || {}),
        ...updates,
      },
    }))
  }

  const submitFeedback = async () => {
    if (!queryLogId) {
      return
    }
    const rating = activeFeedback?.rating
    if (!rating) {
      updateFeedbackState({ error: 'Select thumbs up or thumbs down before submitting.' })
      return
    }

    updateFeedbackState({ submitting: true, error: '', submitted: false })
    try {
      const response = await api.post(`/api/queries/${queryLogId}/feedback/`, {
        rating,
        comment: (activeFeedback?.comment || '').trim(),
      })
      updateFeedbackState({
        submitting: false,
        submitted: true,
        whyFeedback: response?.data?.why_feedback || '',
      })
    } catch (err) {
      const detail = err?.response?.data?.detail
      updateFeedbackState({
        submitting: false,
        submitted: false,
        error: detail || 'Unable to submit feedback right now.',
      })
      console.error(err)
    }
  }

  return (
    <section className="space-y-8">
      <header className="rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)] animate-fade-up">
        <p className="text-xs uppercase tracking-[0.3em] text-cyan-200/70">RAG Console</p>
        <h2 className="font-display text-3xl font-semibold text-white">
          Build grounded prompts and query a local LLM.
        </h2>
        <p className="mt-2 text-sm text-slate-300">
          This console sends retrieved chunks into a structured RAG prompt, then forwards that prompt
          to an Ollama-compatible local model for generation.
        </p>
      </header>

      <div className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
        <div className="space-y-6">
          <div className="rounded-3xl border border-cyan-300/30 bg-cyan-500/10 p-5 text-sm text-cyan-50">
            Paste the one-time agent API key from the Agents page for runtime calls. The key stays only
            in this form state and is not written to browser storage.
          </div>

          {processingMessage ? (
            <div className="rounded-2xl border border-sky-300/40 bg-sky-500/10 p-4 text-sm text-sky-100">
              {processingMessage}
            </div>
          ) : null}

          {refreshingContext ? (
            <div className="rounded-2xl border border-slate-600/70 bg-slate-900/50 p-4 text-sm text-slate-200">
              Refreshing agents and source metadata...
            </div>
          ) : null}

          {contextError ? (
            <div className="rounded-2xl border border-amber-400/40 bg-amber-500/10 p-4 text-sm text-amber-100">
              {contextError}
            </div>
          ) : null}

          {error ? (
            <div className="rounded-2xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-100">
              {error}
            </div>
          ) : null}

          {hasMismatch ? (
            <div className="rounded-2xl border border-amber-400/40 bg-amber-500/10 p-4 text-sm text-amber-100">
              The pasted API key does not match the selected agent. Use an API key generated for the
              currently selected agent and retry.
            </div>
          ) : null}

          <form className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6" onSubmit={handleSubmit}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-display text-xl text-white">Runtime query</h3>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setConversationTurns([])
                    setActiveRun(null)
                    setProcessingMessage('Conversation cleared.')
                  }}
                  className="rounded-xl border border-slate-700/80 bg-slate-900/50 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200 disabled:opacity-70"
                  disabled={submitting || conversationTurns.length === 0}
                >
                  New conversation
                </button>
                <button
                  type="button"
                  onClick={refreshContext}
                  disabled={refreshingContext || loadingAgents || loadingDocuments}
                  className="rounded-xl border border-slate-700/80 bg-slate-900/50 px-3 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200 disabled:opacity-70"
                >
                  {refreshingContext ? 'Refreshing...' : 'Refresh context'}
                </button>
              </div>
            </div>

            <div className="mt-5 space-y-4">
              <div>
                <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Agent</label>
                <select
                  className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/70"
                  name="agentId"
                  value={form.agentId}
                  onChange={handleChange}
                  disabled={loadingAgents || refreshingContext}
                >
                  {agents.length === 0 ? <option value="">No agents available</option> : null}
                  {agents.map((agent) => (
                    <option key={agent.id} value={agent.id}>
                      {agent.name}
                    </option>
                  ))}
                </select>
                {loadingAgents ? (
                  <p className="mt-2 text-xs text-slate-400">Loading available agents...</p>
                ) : null}
              </div>

              <div>
                <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Agent API key</label>
                <input
                  className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/70"
                  name="apiKey"
                  type="password"
                  value={form.apiKey}
                  onChange={handleChange}
                  placeholder="Paste runtime key"
                  autoComplete="off"
                />
              </div>

              <div className="grid gap-4 md:grid-cols-[0.65fr_0.35fr]">
                <div>
                  <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Ollama model</label>
                  <input
                    className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/70"
                    name="model"
                    value={form.model}
                    onChange={handleChange}
                    placeholder="llama3.2"
                  />
                </div>
                <div>
                  <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Top K</label>
                  <input
                    className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/70"
                    name="topK"
                    type="number"
                    min="1"
                    max="20"
                    value={form.topK}
                    onChange={handleChange}
                  />
                </div>
              </div>

              <div>
                <label className="text-xs uppercase tracking-[0.2em] text-slate-400">User query</label>
                <textarea
                  className="mt-2 min-h-[160px] w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/70"
                  name="query"
                  value={form.query}
                  onChange={handleChange}
                  placeholder="Ask a question grounded in the uploaded documents for this agent."
                />
              </div>

              <button
                type="submit"
                className="w-full rounded-2xl border border-cyan-300/70 bg-cyan-400/10 px-4 py-3 text-xs font-semibold uppercase tracking-[0.3em] text-cyan-100 disabled:opacity-70"
                disabled={submitting || loadingAgents || refreshingContext || agents.length === 0}
              >
                {submitting ? 'Processing query...' : 'Build Prompt and Query Local LLM'}
              </button>
            </div>
          </form>

          <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-xl text-white">Session runs</h3>
              <span className="text-xs uppercase tracking-[0.2em] text-slate-500">
                {sessionRuns.length} tracked
              </span>
            </div>
            <div className="mt-4 space-y-3">
              {sessionRuns.length === 0 ? (
                <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
                  No runtime queries yet. Submit one query to inspect answer quality and source grounding.
                </div>
              ) : (
                sessionRuns.map((run) => (
                  <button
                    key={run.id}
                    type="button"
                    onClick={() => setActiveRun(run)}
                    className={`w-full rounded-2xl border p-4 text-left transition ${
                      activeRun?.id === run.id
                        ? 'border-cyan-300/60 bg-cyan-500/10'
                        : 'border-slate-800/70 bg-slate-900/40 hover:border-slate-600/80'
                    }`}
                  >
                    <p className="font-medium text-white">{run.request.query}</p>
                    <p className="mt-1 text-xs uppercase tracking-[0.2em] text-slate-500">
                      {new Date(run.createdAt).toLocaleString()}
                    </p>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Conversation</p>
                <h3 className="mt-1 font-display text-2xl text-white">{displayAgentName}</h3>
              </div>
              {generation?.model ? (
                <span className="rounded-full border border-emerald-400/40 bg-emerald-500/10 px-3 py-1 text-xs uppercase tracking-[0.2em] text-emerald-100">
                  {generation.model}
                </span>
              ) : null}
            </div>

            {!conversationTurns.length ? (
              <div className="mt-5 rounded-2xl border border-dashed border-slate-700/70 bg-slate-900/40 p-6 text-sm text-slate-300">
                Start the conversation by asking a grounded question. Follow-up prompts will retain recent
                chat context.
              </div>
            ) : (
              <div className="mt-5 space-y-3">
                {conversationTurns.map((turn) => (
                  <div
                    key={turn.id}
                    className={`rounded-2xl border p-4 ${
                      turn.role === 'user'
                        ? 'ml-8 border-cyan-400/40 bg-cyan-500/10'
                        : 'mr-8 border-slate-700/80 bg-slate-900/50'
                    }`}
                  >
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-400">
                      {turn.role === 'user' ? 'You' : 'Assistant'}
                    </p>
                    <p className="mt-2 whitespace-pre-wrap text-sm leading-7 text-slate-100">{turn.text}</p>
                    {turn.pending ? (
                      <p className="mt-2 text-xs uppercase tracking-[0.2em] text-cyan-200/80">Generating...</p>
                    ) : null}
                  </div>
                ))}
              </div>
            )}

            {result ? (
              <>
                <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                  <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Retrieved chunks</p>
                    <p className="mt-2 text-2xl font-semibold text-white">{result.retrieval_count}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Provider</p>
                    <p className="mt-2 text-2xl font-semibold text-white">{result.llm_provider}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Retrieval ms</p>
                    <p className="mt-2 text-2xl font-semibold text-white">
                      {latency?.retrieval_ms ?? result?.retrieval_latency_ms ?? 'n/a'}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">LLM gen ms</p>
                    <p className="mt-2 text-2xl font-semibold text-white">
                      {latency?.llm_generation_ms ?? 'n/a'}
                    </p>
                  </div>
                </div>

                <div className="mt-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4">
                  <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Total latency</p>
                  <p className="mt-2 text-2xl font-semibold text-white">{latency?.total_ms ?? 'n/a'}</p>
                </div>

                <div className="mt-4 rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Feedback</p>
                    {activeFeedback?.submitted ? (
                      <span className="rounded-full border border-emerald-400/40 bg-emerald-500/10 px-3 py-1 text-xs uppercase tracking-[0.2em] text-emerald-100">
                        Submitted
                      </span>
                    ) : null}
                  </div>

                  {!queryLogId ? (
                    <p className="mt-3 text-sm text-slate-300">
                      Feedback is unavailable for this run because no query log ID was returned.
                    </p>
                  ) : (
                    <>
                      <div className="mt-3 flex gap-3">
                        <button
                          type="button"
                          onClick={() => updateFeedbackState({ rating: 'thumbs_up', error: '' })}
                          className={`rounded-xl border px-4 py-2 text-sm ${
                            activeFeedback?.rating === 'thumbs_up'
                              ? 'border-emerald-400/60 bg-emerald-500/15 text-emerald-100'
                              : 'border-slate-700/80 bg-slate-950/40 text-slate-200'
                          }`}
                        >
                          Thumbs up
                        </button>
                        <button
                          type="button"
                          onClick={() => updateFeedbackState({ rating: 'thumbs_down', error: '' })}
                          className={`rounded-xl border px-4 py-2 text-sm ${
                            activeFeedback?.rating === 'thumbs_down'
                              ? 'border-rose-400/60 bg-rose-500/15 text-rose-100'
                              : 'border-slate-700/80 bg-slate-950/40 text-slate-200'
                          }`}
                        >
                          Thumbs down
                        </button>
                      </div>

                      <textarea
                        className="mt-3 min-h-[90px] w-full rounded-2xl border border-slate-800/70 bg-slate-950/40 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/70"
                        placeholder="Optional: share what improved or what was missing."
                        value={activeFeedback?.comment || ''}
                        onChange={(event) =>
                          updateFeedbackState({ comment: event.target.value, error: '' })
                        }
                      />

                      {activeFeedback?.error ? (
                        <p className="mt-2 text-sm text-rose-200">{activeFeedback.error}</p>
                      ) : null}

                      <button
                        type="button"
                        onClick={submitFeedback}
                        disabled={Boolean(activeFeedback?.submitting)}
                        className="mt-3 rounded-xl border border-cyan-300/60 bg-cyan-500/10 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-cyan-100 disabled:opacity-70"
                      >
                        {activeFeedback?.submitting ? 'Submitting...' : 'Submit feedback'}
                      </button>

                      {activeFeedback?.whyFeedback ? (
                        <p className="mt-3 text-sm text-slate-300">{activeFeedback.whyFeedback}</p>
                      ) : null}
                    </>
                  )}
                </div>
              </>
            ) : null}
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
              <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Why retrieval transparency matters</p>
              <p className="mt-3 text-sm leading-7 text-slate-300">
                {retrievalDebug?.explanation ||
                  'Retrieval debug logs will appear here after the first run so you can inspect which chunks grounded the answer and distinguish retrieval issues from generation issues.'}
              </p>
            </div>

            <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
              <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Why latency matters</p>
              <p className="mt-3 text-sm leading-7 text-slate-300">
                {latency?.explanation ||
                  'Latency details will appear here after the first run, showing how retrieval and generation time each affect responsiveness and perceived quality.'}
              </p>
            </div>
          </div>

          <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
            <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Why this prompt is structured</p>
            <p className="mt-3 text-sm leading-7 text-slate-300">
              {prompt?.explanation ||
                'The prompt-builder explanation will appear here after the first run, showing why separating instructions, question, and evidence improves factual accuracy.'}
            </p>
          </div>

          <div className="grid gap-6 2xl:grid-cols-[0.9fr_1.1fr]">
            <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
              <h3 className="font-display text-xl text-white">Prompt builder output</h3>
              <div className="mt-4 space-y-4">
                <div>
                  <p className="text-xs uppercase tracking-[0.2em] text-slate-500">System instructions</p>
                  <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-2xl border border-slate-800/70 bg-slate-900/45 p-4 text-xs leading-6 text-slate-200">
                    {prompt?.system_instructions || 'No prompt generated yet.'}
                  </pre>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-[0.2em] text-slate-500">User message</p>
                  <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-2xl border border-slate-800/70 bg-slate-900/45 p-4 text-xs leading-6 text-slate-200">
                    {prompt?.user_message || 'No user payload generated yet.'}
                  </pre>
                </div>
              </div>
            </div>

            <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-xl text-white">Sources used</h3>
                <span className="text-xs uppercase tracking-[0.2em] text-slate-500">
                  {sourceChunks.length} chunks
                </span>
              </div>

              <div className="mt-4 space-y-3">
                {!sourceChunks.length ? (
                  <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
                    {result?.status === 'no_context'
                      ? 'No source chunks were retrieved for this query yet.'
                      : 'Source chunks will appear here after a query.'}
                  </div>
                ) : (
                  sourceChunks.map((chunk, index) => {
                    const documentId = String(
                      chunk?.document_id || chunk?.metadata?.document_id || `unknown-${index}`,
                    )
                    const documentTitle =
                      chunk?.metadata?.document_title ||
                      chunk?.metadata?.title ||
                      documentTitleById.get(documentId) ||
                      `Document ${documentId.slice(0, 8)}`
                    const score = Number(chunk?.score || 0)
                    const snippet = truncateText(chunk?.preview || chunk?.chunk_text, 260)

                    return (
                      <div
                        key={`${documentId}-${chunk?.chunk_index ?? index}-${index}`}
                        className="rounded-2xl border border-slate-800/70 bg-slate-900/45 p-4"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <p className="text-sm font-semibold text-white">{documentTitle}</p>
                          <span className="rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3 py-1 text-xs uppercase tracking-[0.2em] text-cyan-100">
                            score {score.toFixed(3)}
                          </span>
                        </div>
                        <p className="mt-1 text-xs uppercase tracking-[0.2em] text-slate-500">
                          Source {index + 1} • chunk {chunk?.chunk_index ?? 'n/a'} • id {documentId}
                        </p>
                        <p className="mt-3 text-sm leading-7 text-slate-300">
                          {snippet || 'No snippet available for this chunk.'}
                        </p>
                      </div>
                    )
                  })
                )}
              </div>

              {loadingDocuments ? (
                <p className="mt-3 text-xs text-slate-500">Loading document metadata for labels...</p>
              ) : null}
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

export default Chat
