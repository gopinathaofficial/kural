import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { request } from "../../api/http";
import type { RunDetail, Source } from "../../api/types";
import { Overlay } from "../../components/Studio";
import { useMedia } from "../../lib/router";
import { dateLabel, syntheticResearchText } from "../../lib/work";

function original(source: Source) {
  return /^https?:\/\//i.test(source.url) ?
    <a href={source.url} target="_blank" rel="noreferrer" className="quiet">Open original</a>
    : <p className="meta">Original URL unavailable</p>;
}

export function ResearchTab({ run }: { run: RunDetail }) {
  const [params, set] = useSearchParams();
  const narrow = useMedia("(max-width: 1199px)");
  const sourceId = params.get("source");
  const claimId = params.get("claim");
  const { report, sources } = run;
  const claims = report?.facts.filter(fact => fact.id === claimId);
  const claim = claims?.length === 1 ? claims[0] : undefined;
  // Exclude ambiguous IDs entirely: a citation must not resolve by array position.
  const byId = new Map<string, Source | null>();
  for (const source of sources) {
    if (source.id) byId.set(source.id, byId.has(source.id) ? null : source);
  }
  const evidence = sources.filter(src => byId.get(src.id) === src);
  const available = claimId !== null ? evidence.filter(src => claim?.sourceIds.includes(src.id)) : evidence;
  const index = available.findIndex(src => src.id === sourceId);
  const selected = available[index];
  const open = params.has("source") || params.has("claim");
  const trigger = useRef<HTMLElement | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const [excludeError, setExcludeError] = useState("");
  const [excluding, setExcluding] = useState(false);
  const close = () => {
    const next = new URLSearchParams(params);
    next.delete("source");
    next.delete("claim");
    set(next, { replace: true, preventScrollReset: true });
  };
  useEffect(() => {
    if (open) heading.current?.focus({ preventScroll: true });
    else trigger.current?.focus({ preventScroll: true });
  }, [open, sourceId, claimId, narrow]);
  useEffect(() => {
    if (!open || narrow) return;
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !document.querySelector("dialog[open]")) close();
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  });
  const url = (id: string, factId?: string) => {
    const next = new URLSearchParams(params);
    next.delete("claim");
    next.delete("source");
    if (factId) next.set("claim", factId);
    next.set("source", id);
    return `?${next}`;
  };
  const panel = <div className="studio-stack">
    <h3 ref={heading} tabIndex={-1}>{selected?.title ?? "Needs check"}</h3>
    {selected ? <>
      <p className="meta">{selected.domain}
        {selected.publishedAt && ` · Published ${dateLabel(selected.publishedAt)}`}
        {selected.retrievedAt && ` · Retrieved ${dateLabel(selected.retrievedAt)}`}
      </p>
      {selected.excerpt ? <blockquote className="reading">{selected.excerpt}</blockquote>
        : <p className="warning">Needs check · No stored excerpt</p>}
      {original(selected)}
      <button className="quiet" disabled={excluding} onClick={() => {
        setExcluding(true); setExcludeError("");
        void request(`/runs/${encodeURIComponent(run.id)}/exclusions`, {
          method: "POST", body: JSON.stringify({ source_id: selected.id, excluded: true }),
        }).then(() => setExcludeError("Brief marked changed. Existing evidence is unchanged."))
          .catch((err: unknown) => setExcludeError(err instanceof Error ? err.message : "Could not exclude this source."))
          .finally(() => setExcluding(false));
      }}>Exclude from next run</button>
      {excludeError && <p role="status" className="meta">{excludeError}</p>}
      {available.length > 1 && <div className="action-row">
        {index > 0 && <Link preventScrollReset replace className="control" to={url(available[index - 1].id, claim?.id)}>Previous</Link>}
        {index + 1 < available.length && <Link preventScrollReset replace className="control" to={url(available[index + 1].id, claim?.id)}>Next</Link>}
      </div>}
    </> : <p role="alert">No matching evidence for this citation. Close the panel to review the saved sources.</p>}
  </div>;
  const title = selected ? `Evidence ${index + 1} of ${available.length}` : "Evidence";
  const takeaway = [report?.summary, ...(report?.facts.map(fact => fact.claim) ?? []),
    ...sources.map(source => source.excerpt)].find(text => text && !syntheticResearchText(text)) ?? null;
  return <div className="research-columns">
    <article className="report">
      {takeaway ? <section><h2>Key takeaway</h2>
        <p className="reading">{takeaway}</p>
      </section> : report && <section><h2>Key takeaway</h2>
        <p className="notice">No research takeaway was saved for this run. Review the claims and evidence below.</p>
      </section>}
      {!!report?.facts.length && <section>
        <h2>Claims</h2>
        <ol>{report.facts.map((fact, i) => {
          const ids = [...new Set(fact.sourceIds)];
          const citations = ids.map(id => byId.get(id));
          const verified = ["verified", "supported"].includes(fact.support) &&
            !!citations.length && citations.every(source => source?.excerpt);
          return <li className={`claim ${claim === fact && selected ? "selected" : ""}`} key={fact.id}>
            <p className="reading"><span className="meta">[{i + 1}] </span>{fact.claim}</p>
            <div className="action-row">
              <span className={verified ? "verified" : "warning"}>{verified ? "Verified" : "Needs check"}</span>
              {citations.map((src, j) => src
                ? <button key={src.id} className="quiet" onClick={e => {
                  trigger.current = e.currentTarget;
                  set(url(src.id, fact.id), { replace: open, preventScrollReset: true });
                }}>Evidence {sources.indexOf(src) + 1}</button>
                : <span key={ids[j]} className="meta">Missing source: {ids[j]}</span>)}
            </div>
          </li>;
        })}</ol>
      </section>}
      {report && ([["Open gaps", report.openGaps], ["Misconceptions", report.misconceptions], ["Analogies", report.analogies]] as const)
        .map(([label, items]) => !!items.length && <section key={label}><h2>{label}</h2>
          <ul className="reading list-disc pl-5">{items.map((item, i) => <li key={i}>{item}</li>)}</ul>
        </section>)}
      {!report?.summary && !report?.facts.length && <p className="notice">No report has been saved for this run. Check the activity log for details.</p>}
      <section><h2>Sources</h2>
        {!sources.length && <p className="meta">No sources recorded yet.</p>}
        {sources.map((src, i) => <article key={`${src.id}-${i}`} className="source-row">
          {byId.get(src.id) === src ? <Link className="quiet" preventScrollReset replace={open} to={url(src.id)}
            onClick={e => { trigger.current = e.currentTarget; }}>[{i + 1}] {src.title}</Link> : <p>{src.title} · Needs check</p>}
          <p className="meta">{[src.sourceType, src.domain,
            src.score != null && src.scoreRationale ? `Score ${src.score} · ${src.scoreRationale}` : null,
            ].filter(Boolean).join(" · ")}</p>
          {src.excerpt && src !== selected && <p className="reading">{src.excerpt}</p>}
          {original(src)}
        </article>)}
      </section>
    </article>
    {open && (narrow ? <Overlay title={title} onClose={close} className="evidence">{panel}</Overlay> :
      <aside aria-label="Evidence" className="evidence studio-stack">
        <div className="action-row justify-between"><h2>{title}</h2><button className="quiet" aria-label="Close evidence" onClick={close}>Close</button></div>
        {panel}
      </aside>)}
  </div>;
}
