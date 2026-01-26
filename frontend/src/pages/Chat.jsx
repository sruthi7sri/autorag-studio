function Chat() {
  return (
    <section className="space-y-6">
      <header className="rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)] animate-fade-up">
        <p className="text-xs uppercase tracking-[0.3em] text-cyan-200/70">
          Chat Console
        </p>
        <h2 className="font-display text-3xl font-semibold text-white">Chat is coming soon.</h2>
        <p className="mt-2 text-sm text-slate-300">
          This space will host operator conversations, model traces, and
          citations.
        </p>
      </header>

      <div className="rounded-3xl border border-dashed border-cyan-200/40 bg-cyan-200/5 p-10 text-center text-sm text-slate-300">
        No messages yet. Connect a workspace to start chatting.
      </div>
    </section>
  )
}

export default Chat
