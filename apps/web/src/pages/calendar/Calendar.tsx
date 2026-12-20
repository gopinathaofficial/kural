import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { request } from "../../api/http";
import { studio, type Account, type CalPost } from "../../api/studio";
import { AsyncPanel, Overlay, PageHeader } from "../../components/Studio";
import { formatStatus } from "../../lib/format";
import { useMedia } from "../../lib/router";
import { dateLabel, kindLabel } from "../../lib/work";

type Unscheduled = { id: string; title: string; kind: string };
type CalendarData = {
  posts: CalPost[]; unscheduled: Unscheduled[]; timezone?: string; publish_dry_run?: boolean;
};

const KIND_FORMAT: Record<string, { platform: string; format: string }> = {
  reel: { platform: "instagram", format: "reel" },
  carousel: { platform: "instagram", format: "carousel" },
  image_post: { platform: "instagram", format: "image" },
  thread: { platform: "x", format: "thread" },
  linkedin: { platform: "linkedin", format: "text" },
  linkedin_doc: { platform: "linkedin", format: "document" },
  yt_long: { platform: "youtube", format: "video" },
};

async function loadCalendar(from: Date, to: Date, accountId = "", mode = "") {
  const params = new URLSearchParams({ from: from.toISOString(), to: to.toISOString() });
  if (accountId) params.set("account_id", accountId);
  if (mode) params.set("mode", mode);
  const value = await request(`/calendar?${params}`);
  if (!value || typeof value !== "object") throw new Error("Calendar returned no data.");
  return value as CalendarData;
}

function istLocal(value: string) {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "";
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(date);
  const pick = (type: string) => parts.find(part => part.type === type)?.value ?? "";
  return `${pick("year")}-${pick("month")}-${pick("day")}T${pick("hour")}:${pick("minute")}`;
}

function toIstIso(local: string) {
  return `${local}:00+05:30`;
}

function accountLabel(accounts: Account[], accountId?: string | null) {
  if (!accountId) return "Account unavailable";
  const match = accounts.find(row => row.id === accountId || row.account_id === accountId);
  return match?.display_name || match?.platform || accountId;
}

export function CalendarPage() {
  const client = useQueryClient();
  const mobile = useMedia("(max-width: 767px)");
  const [cursor, setCursor] = useState(() => new Date());
  const [view, setView] = useState<"month" | "week" | "agenda">(mobile ? "agenda" : "month");
  const [platform, setPlatform] = useState("");
  const [state, setState] = useState("");
  const [account, setAccount] = useState("");
  const [mode, setMode] = useState("");
  const [selected, setSelected] = useState<CalPost | Unscheduled | null>(null);
  const capabilities = useQuery(studio.capabilities);
  const accounts = useQuery(studio.accounts);
  const range = useMemo(() => {
    const start = new Date(cursor.getFullYear(), cursor.getMonth(), 1);
    const end = new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1);
    return { start, end };
  }, [cursor]);
  const calendar = useQuery({
    queryKey: ["calendar", range.start.toISOString(), account, mode],
    queryFn: () => loadCalendar(range.start, range.end, account, mode),
  });
  const posts = (calendar.data?.posts ?? []).filter(post =>
    (!platform || post.platform === platform) && (!state || post.status === state));
  const days = useMemo(() => {
    const first = new Date(range.start);
    const pad = (first.getDay() + 6) % 7;
    const begin = new Date(first); begin.setDate(1 - pad);
    const count = view === "week" ? 7 : 42;
    const weekStart = new Date(cursor); weekStart.setDate(cursor.getDate() - ((cursor.getDay() + 6) % 7));
    return Array.from({ length: count }, (_, i) => {
      const next = new Date(view === "week" ? weekStart : begin);
      next.setDate((view === "week" ? weekStart : begin).getDate() + i);
      return next;
    });
  }, [range.start, cursor, view]);
  const dryRun = (calendar.data?.publish_dry_run ?? capabilities.data?.publish_dry_run) !== false;
  const timezone = calendar.data?.timezone ?? "Asia/Kolkata";
  const monthLabel = cursor.toLocaleString("en-IN", { month: "long", year: "numeric", timeZone: timezone });

  return <section className="work-page studio-stack">
    <PageHeader title="Calendar" meta={`${timezone} · UTC+05:30`} action={
      <div className="action-row">
        <button className="control" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() - 1, 1))}>Previous</button>
        <button className="control" onClick={() => setCursor(new Date())}>Today</button>
        <button className="control" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1))}>Next</button>
      </div>
    } />
    <p className="meta">{monthLabel}</p>
    <div className="action-row">
      {(["month", "week", "agenda"] as const).map(name =>
        <button key={name} className="tool-tab" aria-pressed={view === name} onClick={() => setView(name)}>{name}</button>)}
    </div>
    <div className="list-filters">
      <label>Account<select value={account} onChange={event => setAccount(event.target.value)}>
        <option value="">All accounts</option>
        {accounts.data?.filter(row => row.id).map(row =>
          <option key={row.id!} value={row.id!}>{row.display_name || row.platform}</option>)}
      </select></label>
      {accounts.data && accounts.data.every(row => !row.id) &&
        <p className="meta">Connected accounts did not return IDs, so the account filter is unavailable.</p>}
      <label>Platform<select value={platform} onChange={event => setPlatform(event.target.value)}>
        <option value="">All platforms</option>
        <option value="instagram">Instagram</option><option value="youtube">YouTube</option>
        <option value="x">X</option><option value="linkedin">LinkedIn</option>
      </select></label>
      <label>State<select value={state} onChange={event => setState(event.target.value)}>
        <option value="">All states</option>
        <option value="dry_run_scheduled">Dry run scheduled</option>
        <option value="dry_run_published">Dry run published</option>
        <option value="scheduled">Scheduled</option>
        <option value="published">Published</option>
        <option value="failed">Failed</option>
      </select></label>
      <label>Mode<select value={mode} onChange={event => setMode(event.target.value)}>
        <option value="">All modes</option>
        <option value="dry_run">Dry run</option>
        <option value="live">Live</option>
      </select></label>
    </div>
    <p className="notice">{dryRun ? "Mode: Dry run · Nothing goes live." : "Live mode is configured. Dry-run entries still cannot convert to live."}
      {" "}Choosing a date never publishes. Local schedules can slip if this machine sleeps.</p>
    <AsyncPanel query={calendar} name="calendar">
      {view === "agenda" ? <div>
        {posts.length === 0 && <p className="notice">No scheduled deliveries in this range.</p>}
        {posts.map(post => <button key={post.id} className="home-row" onClick={() => setSelected(post)}>
          <span className="row-title">{post.title || post.platform}</span>
          <span className="meta">{dateLabel(post.scheduled_at)} · {formatStatus(post.status)} · {post.mode === "live" ? "Live" : "Dry run"}</span>
        </button>)}
      </div> : <div className="calendar-grid">
        {days.map(day => {
          const key = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
          const dayPosts = posts.filter(post => istLocal(post.scheduled_at ?? "").startsWith(key));
          return <div key={key} className="calendar-day">
            <p className="meta">{day.getDate()}</p>
            {dayPosts.map(post => <button key={post.id} className="quiet" onClick={() => setSelected(post)}>
              {post.platform} · {post.title || post.format}
            </button>)}
          </div>;
        })}
      </div>}
      <section>
        <h2>Ready to schedule</h2>
        {(calendar.data?.unscheduled ?? []).length === 0 && <p className="meta">Approved and rendered revisions appear here after review.</p>}
        {(calendar.data?.unscheduled ?? []).map(asset =>
          <button key={asset.id} className="home-row" onClick={() => setSelected(asset)}>
            <span className="row-title">{asset.title}</span><span className="meta">{kindLabel(asset.kind)}</span>
          </button>)}
      </section>
      <section>
        <h2>Dry-run history</h2>
        {posts.filter(post => (post.mode ?? (post.status.startsWith("dry_run") ? "dry_run" : "live")) === "dry_run"
          && post.status.startsWith("dry_run")).map(post =>
          <p key={post.id} className="meta">{post.title || post.platform} · {formatStatus(post.status)} · {dateLabel(post.scheduled_at)}
            {post.asset_version != null ? ` · v${post.asset_version}` : ""}</p>)}
        <h2>Live history</h2>
        {posts.filter(post => post.mode === "live" || (!post.status.startsWith("dry_run") && ["published", "failed"].includes(post.status))).length === 0
          && <p className="meta">No live deliveries in this range.</p>}
        {posts.filter(post => post.mode === "live" || (!post.status.startsWith("dry_run") && ["published", "failed"].includes(post.status))).map(post =>
          <p key={post.id} className="meta">{post.title || post.platform} · {formatStatus(post.status)}</p>)}
      </section>
    </AsyncPanel>
    {selected && <SchedulePanel item={selected} accounts={accounts.data ?? []} dryRun={dryRun} timezone={timezone} onClose={() => setSelected(null)} onSaved={() => {
      setSelected(null); void client.invalidateQueries({ queryKey: ["calendar"] });
    }} />}
  </section>;
}

function SchedulePanel({ item, accounts, dryRun, timezone, onClose, onSaved }: {
  item: CalPost | Unscheduled; accounts: Account[]; dryRun: boolean; timezone: string; onClose: () => void; onSaved: () => void;
}) {
  const scheduled = "scheduled_at" in item;
  const mapped = !scheduled ? KIND_FORMAT[item.kind] : null;
  const detail = useQuery({ ...studio.calendarPost(scheduled ? item.id : ""), enabled: scheduled });
  const post = scheduled ? (detail.data ?? item) : null;
  const [when, setWhen] = useState(() => scheduled && item.scheduled_at ? istLocal(item.scheduled_at) : "");
  const [platform, setPlatform] = useState(scheduled ? item.platform : mapped?.platform ?? "instagram");
  const [format, setFormat] = useState(scheduled ? item.format || "reel" : mapped?.format ?? "image");
  const platformAccounts = accounts.filter(row => row.platform === platform && row.id);
  const [account, setAccount] = useState(() => scheduled && "account_id" in item ? item.account_id ?? "" : platformAccounts[0]?.id ?? "");
  const [caption, setCaption] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const connected = accounts.find(row => row.id === account) ?? accounts.find(row => row.platform === platform);
  const snapshot = post?.snapshot;
  const frozenVersion = post?.asset_version ?? snapshot?.version;
  const frozenMode = post?.mode ?? snapshot?.mode ?? (dryRun ? "dry_run" : "live");

  async function confirm() {
    if (!when) { setError("Choose a date and time."); return; }
    setBusy(true); setError("");
    try {
      const at = toIstIso(when);
      if (scheduled) {
        const saved = await request(`/calendar/${encodeURIComponent(item.id)}`, { method: "PATCH", body: JSON.stringify({ at }) }) as CalPost;
        if (saved.id !== item.id) throw new Error("Reschedule was not confirmed.");
      } else {
        if (item.kind === "blog") throw new Error("A blog cannot be scheduled as a social delivery.");
        const saved = await request("/calendar", { method: "POST", body: JSON.stringify({
          asset_id: item.id, platform, format, at, account_id: account || undefined,
          caption_variant: caption ? { caption } : undefined,
        }) }) as CalPost;
        if (!saved.id || saved.status !== "dry_run_scheduled" || saved.mode !== "dry_run") {
          throw new Error(saved.status ? `Schedule returned ${saved.status}. Dry run was not confirmed.` : "Schedule did not return a delivery.");
        }
        if (!saved.snapshot) throw new Error("Schedule did not freeze a snapshot. Nothing was dispatched.");
      }
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save this schedule.");
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (!scheduled) { onClose(); return; }
    setBusy(true); setError("");
    try {
      await request(`/calendar/${encodeURIComponent(item.id)}`, { method: "DELETE" });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cancel failed. The delivery is unchanged.");
    } finally {
      setBusy(false);
    }
  }

  return <Overlay className="delivery-panel" title="Review delivery" onClose={onClose}>
    <p>{item.title || ("platform" in item ? item.platform : item.kind)}</p>
    {scheduled && <AsyncPanel query={detail} name="delivery" />}
    {scheduled && frozenVersion != null &&
      <p className="meta">Frozen revision v{frozenVersion} stays with this delivery. A newer draft does not replace it.</p>}
    {scheduled && snapshot?.doc && typeof snapshot.doc === "object" && "caption" in snapshot.doc &&
      <p className="reading">{String((snapshot.doc as { caption?: unknown }).caption ?? "")}</p>}
    {post?.thumbnail?.startsWith("/api/") && <img src={post.thumbnail} alt="" />}
    <p className="notice">Mode: {frozenMode === "live" ? "Live" : "Dry run · Nothing goes live"}</p>
    {scheduled && <p className="meta">Account {accountLabel(accounts, post?.account_id ?? snapshot?.account_id)}</p>}
    {!scheduled && <>
      <label>Platform<select value={platform} onChange={event => {
        const next = event.target.value;
        setPlatform(next);
        setAccount(accounts.find(row => row.platform === next && row.id)?.id ?? "");
      }}>
        <option value="instagram">Instagram</option><option value="youtube">YouTube</option>
        <option value="x">X</option><option value="linkedin">LinkedIn</option>
      </select></label>
      <label>Format<input value={format} onChange={event => setFormat(event.target.value)} /></label>
      <label>Caption and cover<textarea value={caption} onChange={event => setCaption(event.target.value)} /></label>
      <label>Account<select value={account} onChange={event => setAccount(event.target.value)}>
        <option value="">Choose account</option>
        {platformAccounts.map(row =>
          <option key={row.id!} value={row.id!}>{row.display_name || row.platform}{row.connected ? "" : " · not connected"}</option>)}
      </select></label>
    </>}
    {!connected?.connected && <p className="meta">No connected account for this platform. Dry-run can still freeze a snapshot. Export remains available from the project.</p>}
    <label>Date and time<input type="datetime-local" value={when} onChange={event => setWhen(event.target.value)} /></label>
    <p className="meta">{post?.timezone ?? timezone} · UTC+05:30. Changing the time does not dispatch the post.</p>
    {error && <p role="alert" className="failure">{error}</p>}
    <div className="action-row">
      <button className="control" onClick={() => scheduled ? void cancel() : onClose()}>{scheduled ? "Cancel delivery" : "Cancel"}</button>
      <button className="control primary" disabled={busy} onClick={() => void confirm()}>
        {busy ? "Saving…" : scheduled ? "Confirm reschedule" : "Schedule dry run"}
      </button>
    </div>
  </Overlay>;
}
