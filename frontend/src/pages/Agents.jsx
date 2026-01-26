const stats = [
  { label: 'Active agents', value: '14', trend: '+3 this week' },
  { label: 'Tool calls', value: '4.2k', trend: '94% success rate' },
  { label: 'Guardrail alerts', value: '18', trend: 'Down 12%' },
]

const agents = [
  {
    name: 'Retriever Alpha',
    role: 'Document retrieval + ranking',
    status: 'Running',
    lastRun: '2 min ago',
  },
  {
    name: 'Planner Beta',
    role: 'Multi-step reasoning',
    status: 'Review',
    lastRun: '15 min ago',
  },
  {
    name: 'Ops Sentinel',
    role: 'Latency + cost watchdog',
    status: 'Running',
    lastRun: '5 min ago',
  },
]

function Agents() {
  return (
    <section className="space-y-8">
      <header className="flex flex-col gap-4 rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)] animate-fade-up">
        <div>
          <p className="text-xs uppercase tracking-[0.3em] text-emerald-200/70">
            Agents Console
          </p>
          <h2 className="font-display text-3xl font-semibold text-white">
            Orchestrate and supervise agent fleets.
          </h2>
          <p className="mt-2 text-sm text-slate-300">
            Track agent roles, tool usage, and policy signals in real time.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button className="rounded-full border border-emerald-400/70 bg-emerald-500/10 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-emerald-100">
            Create agent
          </button>
          <button className="rounded-full border border-slate-700/80 bg-slate-900/40 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200">
            View policies
          </button>
        </div>
      </header>

      <div className="grid gap-4 md:grid-cols-3">
        {stats.map((stat, index) => (
          <div
            key={stat.label}
            className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-5 animate-fade-up"
            style={{ animationDelay: `${index * 120}ms` }}
          >
            <p className="text-xs uppercase tracking-[0.3em] text-slate-500">
              {stat.label}
            </p>
            <p className="mt-3 font-display text-3xl text-white">{stat.value}</p>
            <p className="mt-1 text-sm text-emerald-200/80">{stat.trend}</p>
          </div>
        ))}
      </div>

      <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-xl text-white">Live agent roster</h3>
          <span className="text-xs uppercase tracking-[0.3em] text-slate-500">
            Updated moments ago
          </span>
        </div>
        <div className="mt-6 space-y-4">
          {agents.map((agent) => (
            <div
              key={agent.name}
              className="flex flex-col gap-2 rounded-2xl border border-slate-800/70 bg-slate-900/50 p-4 md:flex-row md:items-center md:justify-between"
            >
              <div>
                <p className="text-base font-semibold text-white">{agent.name}</p>
                <p className="text-sm text-slate-400">{agent.role}</p>
              </div>
              <div className="flex items-center gap-6 text-sm text-slate-300">
                <span className="rounded-full border border-emerald-400/40 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-100">
                  {agent.status}
                </span>
                <span className="text-xs uppercase tracking-[0.3em] text-slate-500">
                  {agent.lastRun}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

export default Agents
