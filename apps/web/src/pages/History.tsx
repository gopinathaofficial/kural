import { useQuery } from "@tanstack/react-query";
import { useDeferredValue, useState } from "react";
import { Link, useParams } from "react-router";
import { request } from "../api/http";
import { AsyncPanel, PageHeader } from "../components/Studio";
import { formatWhen } from "../lib/format";
import { paths } from "../nav";

type Trace = { trace_id: string; name: string; actor: string; started_at: string; steps: number; errors: number; ms: number };
type Step = {
  span_id: string; parent_id: string | null; kind: string; name: string; status: string;
  error: string | null; ms: number; attrs: Record<string, unknown>;
};
const took = (ms: number) => ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;

function Value({ value }: { value: unknown }) {
  const [full, setFull] = useState("");
  let text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  let file: string | undefined;
  if (text.startsWith('{"$text"')) {
    const long = (JSON.parse(text) as { $text: { preview: string; file?: string } }).$text;
    text = long.preview;
    file = long.file;
  }
  return <>
    <pre>{full || text}</pre>
    {file && !full && <button className="quiet" onClick={() => void request(`/traces/text?file=${encodeURIComponent(file)}`)
      .then(body => setFull(typeof body === "string" ? body : JSON.stringify(body, null, 2)))
      .catch((error: Error) => setFull(error.message))}>Show all of it</button>}
  </>;
}

function Detail({ id }: { id: string }) {
  const trace = useQuery({
    queryKey: ["trace", id],
    queryFn: async () => await request(`/traces/${encodeURIComponent(id)}`) as { steps: Step[] },
  });
  const steps = trace.data?.steps ?? [];
  const parents = new Map(steps.map(step => [step.span_id, step.parent_id]));
  const depth = (step: Step) => {
    let level = 0;
    for (let at = step.parent_id; at && level < 6; at = parents.get(at) ?? null) level += 1;
    return level;
  };
  return <section className="work-page studio-stack">
    <PageHeader title={steps[0]?.name ?? "Request"} meta={steps.length === 1 ? "1 step" : `${steps.length} steps`}
      action={<Link className="quiet" to={paths.history}>All history</Link>} />
    <AsyncPanel query={trace} name="history">
      {steps.map(step => <details key={step.span_id} className="trace-step" style={{ marginInlineStart: depth(step) * 16 }}>
        <summary><strong>{step.kind}</strong> {step.name} <span className="meta">{took(step.ms)}</span>
          {step.status === "error" && <span className="failure"> Failed: {step.error}</span>}</summary>
        {Object.entries(step.attrs).map(([key, value]) => <div key={key}><h3>{key.replaceAll("_", " ")}</h3><Value value={value} /></div>)}
      </details>)}
    </AsyncPanel>
  </section>;
}

export function History() {
  const { traceId } = useParams();
  const [text, setText] = useState("");
  const [failed, setFailed] = useState(false);
  const [views, setViews] = useState(false);
  const q = useDeferredValue(text);
  const list = useQuery({
    queryKey: ["traces", q, failed, views], enabled: !traceId, refetchInterval: 5000,
    queryFn: async () => await request(`/traces?limit=50&views=${views}&q=${encodeURIComponent(q)}${failed ? "&status=error" : ""}`) as Trace[],
  });
  if (traceId) return <Detail key={traceId} id={traceId} />;
  return <section className="work-page studio-stack">
    <PageHeader title="History" meta="Every request and job, step by step. Passwords and keys are never saved." />
    <div className="action-row">
      <input id="trace-search" className="control" type="search" aria-label="Search history" placeholder="Search a topic, tool or error"
        value={text} onChange={event => setText(event.target.value)} />
      <label className="action-row"><input id="trace-failed" type="checkbox" checked={failed} onChange={event => setFailed(event.target.checked)} />Only failures</label>
      <label className="action-row"><input id="trace-views" type="checkbox" checked={views} onChange={event => setViews(event.target.checked)} />Page views too</label>
    </div>
    <AsyncPanel query={list} name="history">
      {list.data?.map(item => <div className="home-row" key={item.trace_id}>
        <Link className="row-title" to={`${paths.history}/${item.trace_id}`}>{item.name}</Link>
        <span className="meta">{item.actor} · {formatWhen(item.started_at)} · {item.steps === 1 ? "1 step" : `${item.steps} steps`} · {took(item.ms)}</span>
        {item.errors > 0 && <span className="failure">{item.errors} failed</span>}
      </div>)}
      {list.data?.length === 0 && <p className="meta">Nothing matches yet.</p>}
    </AsyncPanel>
  </section>;
}
