const uploads = [
  {
    name: 'Product docs Q3',
    source: 'Google Drive',
    status: 'Indexing',
    time: '3 min ago',
  },
  {
    name: 'Support tickets batch',
    source: 'Zendesk export',
    status: 'Queued',
    time: '12 min ago',
  },
  {
    name: 'Regulatory updates',
    source: 'S3 ingest',
    status: 'Completed',
    time: '1 hour ago',
  },
]

function Uploads() {
  return (
    <section className="space-y-8">
      <header className="rounded-3xl border border-slate-800/70 bg-slate-950/60 p-6 shadow-[0_25px_80px_-50px_rgba(15,23,42,0.9)] animate-fade-up">
        <p className="text-xs uppercase tracking-[0.3em] text-amber-200/70">
          Uploads Pipeline
        </p>
        <h2 className="font-display text-3xl font-semibold text-white">
          Ingest and curate knowledge sources.
        </h2>
        <p className="mt-2 text-sm text-slate-300">
          Track ingest status, chunking, and vectorization for every dataset.
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="rounded-3xl border border-dashed border-amber-200/40 bg-gradient-to-br from-amber-200/10 via-transparent to-slate-900/40 p-6">
          <h3 className="font-display text-xl text-white">Drop new assets</h3>
          <p className="mt-2 text-sm text-slate-300">
            Drag files here or connect a storage source to start ingestion.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button className="rounded-full border border-amber-300/70 bg-amber-300/20 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-amber-100">
              Upload files
            </button>
            <button className="rounded-full border border-slate-700/80 bg-slate-900/40 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-slate-200">
              Connect source
            </button>
          </div>
        </div>

        <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
          <h3 className="font-display text-xl text-white">Queue health</h3>
          <div className="mt-6 space-y-4">
            <div className="rounded-2xl border border-slate-800/70 bg-slate-900/50 p-4">
              <p className="text-sm text-slate-400">Vectors generated</p>
              <p className="mt-2 font-display text-3xl text-white">1.2M</p>
            </div>
            <div className="rounded-2xl border border-slate-800/70 bg-slate-900/50 p-4">
              <p className="text-sm text-slate-400">Pending reviews</p>
              <p className="mt-2 font-display text-3xl text-white">7</p>
            </div>
          </div>
        </div>
      </div>

      <div className="rounded-3xl border border-slate-800/70 bg-slate-950/50 p-6">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-xl text-white">Recent uploads</h3>
          <span className="text-xs uppercase tracking-[0.3em] text-slate-500">
            Ingest status
          </span>
        </div>
        <div className="mt-6 space-y-4">
          {uploads.map((upload) => (
            <div
              key={upload.name}
              className="flex flex-col gap-2 rounded-2xl border border-slate-800/70 bg-slate-900/50 p-4 md:flex-row md:items-center md:justify-between"
            >
              <div>
                <p className="text-base font-semibold text-white">{upload.name}</p>
                <p className="text-sm text-slate-400">{upload.source}</p>
              </div>
              <div className="flex items-center gap-6 text-sm text-slate-300">
                <span className="rounded-full border border-amber-300/40 bg-amber-500/10 px-3 py-1 text-xs text-amber-100">
                  {upload.status}
                </span>
                <span className="text-xs uppercase tracking-[0.3em] text-slate-500">
                  {upload.time}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

export default Uploads
