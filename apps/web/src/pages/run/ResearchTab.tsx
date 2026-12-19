import type { RunDetail } from "../../api/types";
import { Badge, EmptyState } from "../../components/ui";
import { supportTone } from "../../lib/format";

export function ResearchTab({ run }: { run: RunDetail }) {
  const report = run.report;
  const hasAnything = Boolean(report?.summary || report?.facts.length || run.sources.length);

  if (!hasAnything) {
    return <EmptyState title="No research yet" detail="The report, sources, and fact checks appear after research finishes." />;
  }

  const grouped = new Map<string, typeof run.sources>();
  for (const source of run.sources) {
    const key = source.sourceType || "web";
    const bucket = grouped.get(key) ?? [];
    bucket.push(source);
    grouped.set(key, bucket);
  }

  return (
    <div className="space-y-6">
      <section>
        <h2 className="text-sm font-medium text-zinc-200">Report</h2>
        {report?.summary ? (
          <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-zinc-300">{report.summary}</p>
        ) : (
          <p className="mt-2 text-sm text-zinc-500">No summary in this payload.</p>
        )}
        {report && report.misconceptions.length > 0 ? (
          <ListBlock title="Misconceptions" items={report.misconceptions} />
        ) : null}
        {report && report.analogies.length > 0 ? <ListBlock title="Analogies" items={report.analogies} /> : null}
        {report && report.openGaps.length > 0 ? <ListBlock title="Open gaps" items={report.openGaps} /> : null}
      </section>

      <section>
        <h2 className="text-sm font-medium text-zinc-200">Sources</h2>
        {run.sources.length === 0 ? (
          <div className="mt-2">
            <EmptyState title="No sources" detail="This run has no source rows yet." />
          </div>
        ) : (
          <div className="mt-2 space-y-4">
            {[...grouped.entries()].map(([kind, sources]) => (
              <div key={kind}>
                <h3 className="mb-1 flex items-center gap-2 text-xs uppercase tracking-wide text-zinc-500">
                  <span aria-hidden="true">{iconFor(kind)}</span>
                  {kind}
                  <span className="font-mono text-[11px] text-zinc-600">{sources.length}</span>
                </h3>
                <ul className="divide-y divide-zinc-800 rounded-lg border border-zinc-800">
                  {sources.map((source) => (
                    <li key={source.id} className="px-3 py-2">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <a href={source.url || undefined} className="text-sm text-sky-300 hover:text-sky-200" target="_blank" rel="noreferrer">
                            {source.title}
                          </a>
                          <p className="font-mono text-[11px] text-zinc-500">{source.domain}</p>
                          {source.engagement ? (
                            <p className="mt-1 font-mono text-[11px] text-zinc-500">
                              {Object.entries(source.engagement)
                                .map(([key, value]) => `${key} ${value}`)
                                .join(" · ")}
                            </p>
                          ) : null}
                          {source.excerpt ? <p className="mt-1 text-xs text-zinc-400">{source.excerpt}</p> : null}
                        </div>
                        <span className="font-mono text-xs text-zinc-300">
                          {source.score == null ? "—" : source.score.toFixed(2)}
                        </span>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </section>

      <section>
        <h2 className="text-sm font-medium text-zinc-200">Facts</h2>
        {!report || report.facts.length === 0 ? (
          <div className="mt-2">
            <EmptyState title="No facts" detail="Fact-checked claims will show support badges here." />
          </div>
        ) : (
          <ul className="mt-2 space-y-2">
            {report.facts.map((fact) => (
              <li key={fact.id} className="rounded-lg border border-zinc-800 px-3 py-2">
                <div className="flex items-start justify-between gap-3">
                  <p className="text-sm text-zinc-200">{fact.claim}</p>
                  <Badge className={supportTone(fact.support)}>{fact.support}</Badge>
                </div>
                {fact.sourceIds.length > 0 ? (
                  <p className="mt-1 font-mono text-[11px] text-zinc-500">{fact.sourceIds.join(" · ")}</p>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function iconFor(kind: string): string {
  const icons: Record<string, string> = {
    web: "🌐",
    reddit: "👽",
    github: "💻",
    hn: "Y",
    youtube: "▶",
    stackoverflow: "SO",
    devto: "DEV",
    arxiv: "χ",
    hf_papers: "HF",
    lobsters: "🦞",
    rss: "RSS",
    x: "𝕏",
    linkedin: "in",
  };
  return icons[kind] ?? "•";
}

function ListBlock({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="mt-3">
      <h3 className="text-xs uppercase tracking-wide text-zinc-500">{title}</h3>
      <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-zinc-300">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}
