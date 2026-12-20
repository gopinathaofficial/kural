import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { studio, type AnalyticsSync } from "../../api/studio";
import { AsyncPanel, PageHeader } from "../../components/Studio";
import { formatWhen } from "../../lib/format";

type Overview = {
  totals?: { views?: number; reach?: number; likes?: number; comments?: number; posts?: number };
  series?: Array<Record<string, string | number>>;
  last_sync?: string | null;
  coverage?: AnalyticsSync["coverage"];
  definition?: string;
};
type TopPost = { id: string; platform: string; views?: number | null; reach?: number | null; url?: string | null };

function metric(value: number | null | undefined, label: string) {
  if (value == null) return `${label} unavailable`;
  return String(value);
}

export function AnalyticsPage({ projectId }: { projectId?: string }) {
  const client = useQueryClient();
  const [metricKey, setMetricKey] = useState<"views" | "reach">("views");
  const [selected, setSelected] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncError, setSyncError] = useState("");
  const overview = useQuery(studio.analyticsOverview);
  const posts = useQuery(studio.analyticsPosts);
  const sync = useQuery(studio.analyticsSync);
  const queue = useQuery({ ...studio.queue(), enabled: !!projectId });
  const project = useQuery({ ...studio.project(projectId ?? ""), enabled: !!projectId });
  const detail = useQuery({ ...studio.analyticsPost(selected ?? ""), enabled: !!selected });
  const data = overview.data as Overview | undefined;
  const totals = data?.totals;
  const series = data?.series;
  const status = sync.data;
  const lastSync = status?.last_sync ?? data?.last_sync ?? null;
  const coverage = status?.coverage ?? data?.coverage;
  const definition = status?.definition ?? data?.definition;
  const assetIds = new Set(project.data?.assets.map(asset => asset.id) ?? []);
  const projectPostIds = new Set((queue.data ?? []).filter(row => row.asset_id && assetIds.has(row.asset_id)).map(row => row.id));
  const ranked = ((posts.data ?? []) as TopPost[])
    .filter(post => !projectId || projectPostIds.has(post.id))
    .sort((a, b) => (b[metricKey] ?? -1) - (a[metricKey] ?? -1));
  const empty = overview.data && posts.data && (totals?.posts ?? 0) === 0 && ranked.length === 0;

  async function refreshSync() {
    setSyncing(true); setSyncError("");
    try {
      const result = await studio.syncAnalytics();
      if (result.last_sync === undefined || !result.coverage) {
        throw new Error("Sync finished without a coverage report.");
      }
      await client.invalidateQueries({ queryKey: ["analytics"] });
    } catch (err) {
      setSyncError(err instanceof Error ? err.message : "Analytics sync failed.");
    } finally {
      setSyncing(false);
    }
  }

  return <section className="work-page studio-stack">
    {!projectId && <PageHeader title="Insights" meta="Last 28 days" action={
      <button className="control" disabled={syncing} onClick={() => void refreshSync()}>{syncing ? "Syncing…" : "Sync metrics"}</button>
    } />}
    {projectId && <h2>Results</h2>}
    <AsyncPanel query={overview} name="insights" />
    <AsyncPanel query={posts} name="posts" />
    <AsyncPanel query={sync} name="sync" />
    {syncError && <p role="alert" className="failure">{syncError}</p>}
    {empty && <p className="notice">No live post metrics yet. Simulated deliveries are not counted as performance.</p>}
    {(overview.data || sync.data) && <>
      <div className="action-row">
        <label>Metric<select value={metricKey} onChange={event => setMetricKey(event.target.value as "views" | "reach")}>
          <option value="views">Views</option>
          <option value="reach">Reach</option>
        </select></label>
      </div>
      <dl className="insight-metrics">
        <div><dt>Views</dt><dd>{metric(totals?.views, "Views")}</dd></div>
        <div><dt>Reach</dt><dd>{metric(totals?.reach, "Reach")}</dd></div>
        <div><dt>Posts</dt><dd>{metric(totals?.posts, "Posts")}</dd></div>
      </dl>
      <p className="meta">Last sync {lastSync ? formatWhen(lastSync) : "unavailable"}
        {coverage ? ` · Coverage ${coverage.with_metrics} of ${coverage.live_posts} live posts · ${coverage.missing} missing` : " · Coverage unavailable"}</p>
      {definition && <p className="meta">{definition}</p>}
      <section>
        <h2>{metricKey === "views" ? "Views" : "Reach"} over time</h2>
        {!series?.length ? <p className="meta">No interval series is available.</p>
          : <ol className="reading">{series.map((row, i) =>
            <li key={i}>{String(row.day ?? "Day unavailable")}: {String(row[metricKey] ?? row.instagram ?? "Value unavailable")}</li>)}</ol>}
      </section>
    </>}
    {posts.data && <section>
      <h2>Posts</h2>
      {ranked.length === 0 ? <p className="meta">No live posts to rank.</p>
        : ranked.map(post => <button key={post.id} className="home-row" onClick={() => setSelected(post.id)}>
          <span className="row-title">{post.id}</span>
          <span className="meta">{post.platform} · {metric(metricKey === "views" ? post.views : post.reach, metricKey)}</span>
        </button>)}
    </section>}
    {selected && <AsyncPanel query={detail} name="post metrics">
      {detail.data && <>
        <p>Total {metric(detail.data.total as number | null, "Total")}</p>
        <p>Growth {detail.data.growth == null ? "Growth unavailable" : String(detail.data.growth)}</p>
        {detail.data.missing ? <p className="notice">No metric readings for this post.</p> : null}
        {Array.isArray(detail.data.series) && <ol className="reading">
          {(detail.data.series as Array<{ ts?: string; cumulative?: number; interval?: number | null }>).map((point, i) =>
            <li key={i}>{point.ts ?? "Time unavailable"} · total {point.cumulative ?? "unavailable"} · growth {point.interval == null ? "unavailable" : point.interval}</li>)}
        </ol>}
      </>}
    </AsyncPanel>}
  </section>;
}
