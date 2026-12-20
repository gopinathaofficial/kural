import { onlineManager } from "@tanstack/react-query";
import { useEffect, useLayoutEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { Link } from "react-router";
import { ApiError } from "../api/types";
import { formatWhen } from "../lib/format";
import { paths } from "../nav";

export function PageHeader({ title, meta, action }: { title: string; meta?: ReactNode; action?: ReactNode }) {
  return <div className="page-heading">
    <div><h1>{title}</h1>{meta && <div className="meta">{meta}</div>}</div>
    {action}
  </div>;
}

export function NotFound({ title, to = paths.projects, label = "Back to projects" }: {
  title: string; to?: string; label?: string;
}) {
  return <section className="studio-stack"><PageHeader title={title} /><Link className="quiet" to={to}>{label}</Link></section>;
}

type Result = {
  isPending: boolean; error: Error | null; data: unknown; dataUpdatedAt: number;
  fetchStatus: string; refetch: () => Promise<unknown>;
};
const subscribeOnline = (notify: () => void) => onlineManager.subscribe(notify);
const isOnline = () => onlineManager.isOnline();

export function AsyncPanel({ query, name, children, page = false }: {
  query: Result; name: string; children?: ReactNode; page?: boolean;
}) {
  const online = useSyncExternalStore(subscribeOnline, isOnline);
  const missing = query.error instanceof ApiError && query.error.status === 404;
  if (missing && page) return <NotFound title={`${name} not found`} />;
  const offline = !online || query.fetchStatus === "paused";
  return <>
    {page && !query.data && <h1>{name}</h1>}
    {(query.error || offline) && <div role="alert" className="notice">
      {offline ? `Offline. Reconnect to load ${name}.` : `Could not load ${name}: ${query.error?.message}`}
      {!!query.dataUpdatedAt && ` Last updated ${formatWhen(new Date(query.dataUpdatedAt).toISOString())}.`}
      <button className="quiet" onClick={() => void query.refetch()}>Retry</button>
    </div>}
    {query.isPending && !offline && <div className="skeleton" role="status" aria-label={`Loading ${name}`}>
      <span className="sr-only">Loading {name}…</span><div /><div /><div />
    </div>}
    {!missing && children}
  </>;
}

export function Overlay({ title, onClose, children, kind = "drawer", className = "" }: {
  title: string; onClose: () => void; children: ReactNode;
  kind?: "drawer" | "dialog" | "menu"; className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const el = ref.current!;
    const trigger = document.activeElement;
    el.showModal();
    el.querySelector<HTMLElement>("[data-initial-focus]")?.focus({ preventScroll: true });
    return () => {
      el.close();
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true });
    };
  }, []);
  return <dialog ref={ref} aria-label={title} className={`studio-overlay ${kind} ${className}`}
    onCancel={event => { event.preventDefault(); onClose(); }}
    onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="overlay-inner">
      <div className="overlay-title"><h2>{title}</h2>
        <button className="quiet" onClick={onClose} aria-label={`Close ${title}`}>Close</button>
      </div>
      {children}
    </div>
  </dialog>;
}

export function Pagination({ page, total, size, change }: {
  page: number; total: number; size: number; change: (key: string, value: string) => void;
}) {
  if (!total) return null;
  const from = (page - 1) * size + 1;
  return <div className="pager">
    <span className="meta">{from <= total ? `${from}–${Math.min(page * size, total)} of ${total}` : `${total} results`}</span>
    <button className="control" disabled={page <= 1} onClick={() => change("page", String(page - 1))}>Prev</button>
    <button className="control" disabled={page * size >= total} onClick={() => change("page", String(page + 1))}>Next</button>
  </div>;
}

export function SearchField({ value, label, change }: { value: string; label: string; change: (key: string, value: string) => void }) {
  const ref = useRef<HTMLInputElement>(null);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (ref.current) ref.current.value = value;
    return () => window.clearTimeout(timer.current);
  }, [value]);
  return <label>Search<input type="search" placeholder={label} ref={ref} defaultValue={value}
    onChange={e => {
      const text = e.target.value;
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => change("q", text), 250);
    }} /></label>;
}
