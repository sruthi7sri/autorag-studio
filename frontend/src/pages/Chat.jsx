import { startTransition, useEffect, useState } from 'react'
import api from '../lib/api'

function Chat() {
  const [agents, setAgents] = useState([])
  const [loadingAgents, setLoadingAgents] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [sessionRuns, setSessionRuns] = useState([])
  const [activeRun, setActiveRun] = useState(null)
  const [feedbackState, setFeedbackState] = useState({})
  const [form, setForm] = useState({
    agentId: '',
    apiKey: '',
    query: '',
    topK: 4,
    model: 'llama3.2',
  })

  useEffect(() => {
    const loadAgents = async () => {
      try {
        const response = await api.get('/api/agents/')
        setAgents(response.data)
        setForm((prev) => ({
          ...prev,
          agentId: prev.agentId || response.data[0]?.id || '',
        }))
      } catch (err) {
        setError('Unable to load agents for the chat console.')
        console.error(err)
      } finally {
        setLoadingAgents(false)
      }
    }

    loadAgents()
  }, [])

  const handleChange = (event) => {
    const { name, value } = event.target
    setForm((prev) => ({ ...prev, [name]: value }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')

    if (!form.apiKey.trim()) {
      setError('Paste an agent API key before sending a runtime query.')
      return
    }

    if (!form.query.trim()) {
      setError('Enter a user query to build a RAG prompt and request an answer.')
      return
    }

    setSubmitting(true)

    try {
      const response = await api.post(
        '/api/query/',
        {
          query: form.query.trim(),
          top_k: Number(form.topK),
          model: form.model.trim() || undefined,
        },
        {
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
          query: form.query.trim(),
        },
        response: response.data,
      }

      setActiveRun(run)
      startTransition(() => {
        setSessionRuns((prev) => [run, ...prev].slice(0, 6))
      })
      setForm((prev) => ({ ...prev, query: '' }))
    } catch (err) {
      const detail = err?.response?.data?.detail
      setError(detail || 'Query failed. Check runtime service availability and the pasted agent key.')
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
  const queryLogId = activeRun?.response?.query_log_id
  const activeFeedback = queryLogId ? feedbackState[queryLogId] || {} : null
  const hasMismatch =
    Boolean(runtimeAgent?.id) && Boolean(form.agentId) && runtimeAgent.id !== form.agentId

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

          {error ? (
            <div className="rounded-2xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-100">
              {error}
            </div>
          ) : null}

          {hasMismatch ? (
            <div className="rounded-2xl border border-amber-400/40 bg-amber-500/10 p-4 text-sm text-amber-100">
              The pasted API key resolved to <span className="font-semibold">{runtimeAgent?.name}</span>,
              which does not match the selected agent. The runtime result below shows the actual agent
              accepted by the execution service.
            </div>
          ) : null}

          <form className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6" onSubmit={handleSubmit}>
            <h3 className="font-display text-xl text-white">Runtime query</h3>
            <div className="mt-5 space-y-4">
              <div>
                <label className="text-xs uppercase tracking-[0.2em] text-slate-400">Agent</label>
                <select
                  className="mt-2 w-full rounded-2xl border border-slate-800/70 bg-slate-900/60 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/70"
                  name="agentId"
                  value={form.agentId}
                  onChange={handleChange}
                  disabled={loadingAgents}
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
                className="w-full rounded-2xl border border-cyan-300/70 bg-cyan-400/10 px-4 py-3 text-xs font-semibold uppercase tracking-[0.3em] text-cyan-100"
                disabled={submitting || loadingAgents}
              >
                {submitting ? 'Generating...' : 'Build Prompt and Query Local LLM'}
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
                  No runtime queries yet.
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
                <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Generated answer</p>
                <h3 className="mt-1 font-display text-2xl text-white">
                  {runtimeAgent?.name || selectedAgent?.name || 'Awaiting first run'}
                </h3>
              </div>
              {generation?.model ? (
                <span className="rounded-full border border-emerald-400/40 bg-emerald-500/10 px-3 py-1 text-xs uppercase tracking-[0.2em] text-emerald-100">
                  {generation.model}
                </span>
              ) : null}
            </div>

            {!result ? (
              <div className="mt-5 rounded-2xl border border-dashed border-slate-700/70 bg-slate-900/40 p-6 text-sm text-slate-300">
                Run a query to inspect the constructed prompt, retrieved chunks, and the Ollama answer.
              </div>
            ) : (
              <>
                <div className="mt-5 rounded-2xl border border-slate-800/70 bg-slate-900/45 p-5">
                  <p className="text-xs uppercase tracking-[0.2em] text-slate-500">Answer</p>
                  <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-slate-100">{result.answer}</p>
                </div>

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
            )}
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
                <h3 className="font-display text-xl text-white">Retrieval debug log</h3>
                <span className="text-xs uppercase tracking-[0.2em] text-slate-500">
                  {retrievalDebug?.retrieval_count || result?.retrieval_count || 0} chunks
                </span>
              </div>

              <div className="mt-4 space-y-4">
                {!retrievalDebug?.chunks?.length && !result?.retrieved_chunks?.length ? (
                  <div className="rounded-2xl border border-slate-800/70 bg-slate-900/40 p-4 text-sm text-slate-300">
                    Retrieved chunk logs will appear here after a query.
                  </div>
                ) : (
                  (retrievalDebug?.chunks || result?.retrieved_chunks || []).map((chunk, index) => (
                    <div
                      key={`${chunk.document_id}-${chunk.chunk_index}-${index}`}
                      className="rounded-2xl border border-slate-800/70 bg-slate-900/45 p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <p className="font-medium text-white">
                          Source {index + 1}: {chunk.document_id}
                        </p>
                        <span className="rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3 py-1 text-xs uppercase tracking-[0.2em] text-cyan-100">
                          score {Number(chunk.score || 0).toFixed(3)}
                        </span>
                      </div>
                      <p className="mt-1 text-xs uppercase tracking-[0.2em] text-slate-500">
                        chunk_index {chunk.chunk_index}
                      </p>
                      <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-slate-300">
                        {chunk.preview || chunk.chunk_text}
                      </p>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

export default Chat
