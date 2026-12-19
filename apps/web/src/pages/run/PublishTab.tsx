import { useMemo, useState } from "react";
import { getClient } from "../../api/client";
import type { PlatformCaptions, RunDetail } from "../../api/types";
import { Badge, Button, EmptyState, Field, Input, Textarea } from "../../components/ui";
import { formatStatus, statusTone } from "../../lib/format";

const PLATFORMS = ["youtube", "instagram"] as const;

export function PublishTab({ run, onChanged }: { run: RunDetail; onChanged: () => Promise<void> }) {
  const initial = useMemo<PlatformCaptions>(
    () =>
      run.script?.captions ?? {
        youtube: { title: "", description: "" },
        instagram: { caption: "", hashtags: [] },
      },
    [run.script],
  );
  const [platforms, setPlatforms] = useState<string[]>(["youtube", "instagram"]);
  const [scheduled, setScheduled] = useState("");
  const [youtubeTitle, setYoutubeTitle] = useState(initial.youtube.title);
  const [youtubeDescription, setYoutubeDescription] = useState(initial.youtube.description);
  const [instagramCaption, setInstagramCaption] = useState(initial.instagram.caption);
  const [hashtags, setHashtags] = useState(initial.instagram.hashtags.join(" "));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);

  const toggle = (platform: string) => {
    setPlatforms((prev) => (prev.includes(platform) ? prev.filter((item) => item !== platform) : [...prev, platform]));
  };

  const publish = async () => {
    if (!run.render) return;
    setBusy(true);
    setError(null);
    try {
      const response = await getClient().publish(run.render.id, {
        platforms,
        scheduled_at: scheduled ? new Date(scheduled).toISOString() : null,
        captions: {
          youtube: { title: youtubeTitle, description: youtubeDescription },
          instagram: {
            caption: instagramCaption,
            hashtags: hashtags
              .split(/[,\s]+/)
              .map((tag) => tag.trim())
              .filter(Boolean),
          },
        },
      });
      setResult(response.message);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Publish failed");
    } finally {
      setBusy(false);
    }
  };

  if (!run.render) {
    return <EmptyState title="Nothing to publish" detail="A finished render is required before Approve & Publish." />;
  }

  return (
    <div className="space-y-5">
      <section className="grid gap-4 md:grid-cols-2">
        <div className="space-y-3 rounded-lg border border-zinc-800 p-3">
          <h2 className="text-sm font-medium">YouTube</h2>
          <Field label="Title" htmlFor="yt-title">
            <Input id="yt-title" value={youtubeTitle} onChange={(event) => setYoutubeTitle(event.target.value)} />
          </Field>
          <Field label="Description" htmlFor="yt-desc">
            <Textarea id="yt-desc" value={youtubeDescription} onChange={(event) => setYoutubeDescription(event.target.value)} />
          </Field>
        </div>
        <div className="space-y-3 rounded-lg border border-zinc-800 p-3">
          <h2 className="text-sm font-medium">Instagram</h2>
          <Field label="Caption" htmlFor="ig-caption">
            <Textarea id="ig-caption" value={instagramCaption} onChange={(event) => setInstagramCaption(event.target.value)} />
          </Field>
          <Field label="Hashtags" htmlFor="ig-tags" hint="Space or comma separated.">
            <Input id="ig-tags" value={hashtags} onChange={(event) => setHashtags(event.target.value)} />
          </Field>
        </div>
      </section>

      <fieldset className="space-y-2">
        <legend className="text-xs font-medium uppercase tracking-wide text-zinc-400">Platforms</legend>
        <div className="flex gap-4">
          {PLATFORMS.map((platform) => (
            <label key={platform} className="flex items-center gap-2 text-sm" htmlFor={`platform-${platform}`}>
              <input
                id={`platform-${platform}`}
                type="checkbox"
                checked={platforms.includes(platform)}
                onChange={() => toggle(platform)}
                className="accent-sky-400"
              />
              {platform}
            </label>
          ))}
        </div>
      </fieldset>

      <Field label="Schedule" htmlFor="schedule" hint="Leave empty to publish now.">
        <Input id="schedule" type="datetime-local" value={scheduled} onChange={(event) => setScheduled(event.target.value)} />
      </Field>

      {run.posts.length > 0 ? (
        <ul className="divide-y divide-zinc-800 rounded-lg border border-zinc-800">
          {run.posts.map((post) => (
            <li key={post.id} className="flex items-center justify-between px-3 py-2 text-sm">
              <span>{post.platform}</span>
              <Badge className={statusTone(post.status)}>{formatStatus(post.status)}</Badge>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title="No posts yet" detail="Published or dry-run posts will list here." />
      )}

      {error ? <p className="text-sm text-red-400">{error}</p> : null}
      {result ? (
        <p className="text-sm text-emerald-300" data-testid="publish-result">
          {result}
        </p>
      ) : null}

      <Button disabled={busy || platforms.length === 0} onClick={() => void publish()}>
        {busy ? "Publishing…" : "Approve & Publish"}
      </Button>
    </div>
  );
}
