import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, ErrorState, LoadingState } from "../../components/ui";

type Overview = {
  totals: { views: number; reach: number; engagement_rate: number; posts: number; followers_gained: number | null };
  series: Array<Record<string, string | number>>;
  by_pillar: Record<string, number>;
  heatmap: Record<string, number>;
};

type TopPost = { id: string; platform: string; views: number; reach: number };

export function AnalyticsPage() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [posts, setPosts] = useState<TopPost[]>([]);
  const [insights, setInsights] = useState<{ summary?: string; recommendations?: Array<{ action: string }> } | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<{ series: Array<{ ts: string; views: number }>; retention?: { curve?: number[][] } } | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    Promise.all([
      fetch("/api/analytics/overview?range=28d").then((r) => r.json() as Promise<Overview>),
      fetch("/api/analytics/posts?sort=views&limit=50").then((r) => r.json() as Promise<TopPost[]>),
      fetch("/api/analytics/insights/latest").then((r) => r.json() as Promise<{ summary?: string; recommendations?: Array<{ action: string }> }>),
    ])
      .then(([ov, top, ins]) => {
        setOverview(ov);
        setPosts(Array.isArray(top) ? top : []);
        setInsights(ins);
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load analytics"));
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (!selected) return;
    fetch(`/api/analytics/posts/${selected}`)
      .then((r) => r.json())
      .then(setDetail)
      .catch(() => setDetail(null));
  }, [selected]);

  if (error) return <ErrorState title="Analytics unavailable" detail={error} onRetry={load} />;
  if (!overview) return <LoadingState label="Loading analytics…" />;

  const pillarData = Object.entries(overview.by_pillar ?? {}).map(([pillar, views]) => ({ pillar, views }));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold">Analytics</h1>
        <Button variant="ghost" onClick={() => void fetch("/api/analytics/sync", { method: "POST" }).then(load)}>
          Sync now
        </Button>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {[
          ["Views", overview.totals.views],
          ["Reach", overview.totals.reach],
          ["Engagement", overview.totals.engagement_rate.toFixed(3)],
          ["Followers", overview.totals.followers_gained ?? "—"],
          ["Posts", overview.totals.posts],
        ].map(([label, value]) => (
          <div key={String(label)} className="rounded-lg border border-zinc-800 p-3">
            <p className="text-xs text-zinc-500">{label}</p>
            <p className="text-xl font-semibold">{value}</p>
          </div>
        ))}
      </div>
      <div className="h-64 rounded-lg border border-zinc-800 p-2">
        <ResponsiveContainer>
          <LineChart data={overview.series}>
            <CartesianGrid stroke="#27272a" />
            <XAxis dataKey="day" stroke="#71717a" />
            <YAxis stroke="#71717a" />
            <Tooltip />
            <Line type="monotone" dataKey="instagram" stroke="#38bdf8" dot={false} />
            <Line type="monotone" dataKey="youtube" stroke="#f87171" dot={false} />
            <Line type="monotone" dataKey="x" stroke="#a1a1aa" dot={false} />
            <Line type="monotone" dataKey="linkedin" stroke="#60a5fa" dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="h-56 rounded-lg border border-zinc-800 p-2">
        <ResponsiveContainer>
          <BarChart data={pillarData}>
            <CartesianGrid stroke="#27272a" />
            <XAxis dataKey="pillar" stroke="#71717a" />
            <YAxis stroke="#71717a" />
            <Tooltip />
            <Bar dataKey="views" fill="#38bdf8" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div>
        <p className="mb-2 text-sm font-medium">Weekday × hour</p>
        <div className="grid grid-cols-12 gap-1 text-[10px] text-zinc-500">
          {Object.entries(overview.heatmap ?? {}).map(([key, value]) => (
            <div key={key} className="rounded bg-zinc-900 p-1" title={key}>
              {value}
            </div>
          ))}
        </div>
      </div>
      <table className="w-full text-left text-sm">
        <thead className="text-xs uppercase text-zinc-500">
          <tr>
            <th>Post</th>
            <th>Platform</th>
            <th>Views</th>
          </tr>
        </thead>
        <tbody>
          {posts.map((post) => (
            <tr key={post.id} className="cursor-pointer border-t border-zinc-800" onClick={() => setSelected(post.id)}>
              <td className="py-2">{post.id}</td>
              <td>{post.platform}</td>
              <td>{post.views}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {selected && detail ? (
        <aside className="rounded-lg border border-zinc-800 p-3">
          <p className="mb-2 text-sm font-medium">Post {selected}</p>
          <div className="h-40">
            <ResponsiveContainer>
              <LineChart data={detail.series}>
                <XAxis dataKey="ts" hide />
                <YAxis />
                <Tooltip />
                <Line dataKey="views" stroke="#38bdf8" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          {detail.retention?.curve ? <p className="text-xs text-zinc-500">Retention points: {detail.retention.curve.length}</p> : null}
        </aside>
      ) : null}
      <div className="rounded-lg border border-zinc-800 p-3">
        <p className="text-sm font-medium">Insights</p>
        <p className="mt-1 text-sm text-zinc-400">{insights?.summary || "No weekly report yet."}</p>
        <ul className="mt-2 list-disc pl-5 text-sm text-zinc-300">
          {(insights?.recommendations ?? []).map((item) => (
            <li key={item.action}>{item.action}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
