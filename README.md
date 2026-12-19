# Kural

Kural is a local agentic studio for tech reels. You give it a topic. It researches the topic in depth with DeepSeek, using a self-hosted SearXNG for search. It then writes and self-critiques a reel script and renders a 1080x1920 MP4 with a Remotion + GSAP template. Finally, it publishes to YouTube Shorts and Instagram Reels, behind human approval gates.

Everything runs locally with `docker compose`. The only external services are DeepSeek and the social APIs.

## Layout

```
docker-compose.yml  .env.example  Makefile  README.md
infra/searxng/                  SearXNG config (settings.yml, JSON output enabled) + image
apps/api/                       Python 3.12, FastAPI + LangGraph + arq (uv)
  src/kural/
    config.py                   all settings (pydantic-settings, env vars)
    main.py                     FastAPI app, routes under /api
    worker.py                   arq WorkerSettings
    deps.py                     FastAPI dependencies
    llm/ tools/ agents/{research,script}/ reel/ render/ publish/ db/ api/
  alembic/                      migrations (target metadata: kural.db.base.Base)
  tests/{unit,integration,fixtures}/
apps/renderer/                  Remotion + GSAP reel template + Fastify server (server/)
apps/web/                       Vite + React + TS + Tailwind UI, served by nginx
tests/e2e/                      tests against a running stack (`make e2e`)
data/                           local data (gitignored)
```

## Services

| Service    | Port (host)      | Notes                                                    |
|------------|------------------|----------------------------------------------------------|
| `api`      | 8000             | FastAPI, `GET /api/health`                               |
| `worker`   | none             | `arq kural.worker.WorkerSettings`, same image as `api`   |
| `renderer` | 127.0.0.1:3100   | Node 22, Remotion, ffmpeg, `GET /health`                 |
| `web`      | 5173             | nginx serving the UI, proxies `/api` to `api:8000`       |
| `postgres` | none             | postgres:16, volume `pgdata`                             |
| `redis`    | none             | redis:7                                                  |
| `searxng`  | 8080             | `/search?q=...&format=json`                              |

Volumes:
- `pgdata` holds the Postgres data.
- `kural-data` is mounted at `/data` in `api`, `worker` and `renderer`.
- `hf-cache` holds the Kokoro and Whisper model cache.

## Quick start

```bash
cp .env.example .env          # fill in DEEPSEEK_API_KEY, FERNET_KEY, ...
make up                       # docker compose up -d --build
curl localhost:8000/api/health
# {"status":"ok","db":true,"redis":true,"searxng":true,"renderer":true}
```

Open the UI at [http://localhost:5173](http://localhost:5173). Create a run from **New Run**, then follow Live, Research, Script, Video, and Publish.

On WSL2 this needs a Docker engine (Docker Desktop or a native engine). Give it at least 8 GB of memory for rendering.

If Docker Desktop's WSL integration is off for your distro, `docker` inside WSL is only a shim and prints "could not be found in this WSL 2 distro". Use the Windows client:

```bash
make up COMPOSE="docker.exe compose"
# or
docker.exe compose up -d --build
```

`docker.exe` and `docker.exe compose` talk to Docker Desktop. The Linux `docker` binary in this WSL distro is a stub. The stack uses named volumes, so both clients work once the engine is up. The SearXNG settings are baked into the `searxng` image, so run `docker compose build searxng` after editing `infra/searxng/settings.yml`.

Postgres is published on `localhost:5432` and Redis on `localhost:6379` so host-side tests can reach the compose services.

### DeepSeek

Put a key from [platform.deepseek.com](https://platform.deepseek.com) in `.env`:

```
DEEPSEEK_API_KEY=sk-...
```

If the key is empty, a run fails with a clear error unless `KURAL_FAKE_LLM=1`. Fake mode uses canned research and script JSON so the UI and e2e can run without DeepSeek. Search, fetch, render, and QA still run for real.

### Google app (YouTube Shorts)

1. Create a Google Cloud project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen (External, add yourself as a test user).
3. Create an OAuth client of type **Web application**.
4. Add authorized redirect URI `http://localhost:8000/api/auth/youtube/callback`.
5. Put `YT_CLIENT_ID` and `YT_CLIENT_SECRET` in `.env`.
6. In the UI Settings page, click Connect YouTube. Uploads default to `YT_PRIVACY_STATUS=private`.

### Meta app (Instagram Reels)

1. Use an Instagram Business or Creator account linked to a Facebook Page.
2. Create a Meta app and add the Instagram Graph API with `instagram_business_content_publish`.
3. Generate a long-lived user token and paste it in Settings. Set `IG_USER_ID` to the Instagram professional account id.
4. Tokens are stored encrypted with `FERNET_KEY`. Refresh the token before day 50.

Leave `PUBLISH_DRY_RUN=true` until those credentials exist. Dry-run records two posts and makes no YouTube or Instagram calls.

### Data backup

Named volume `kural-data` holds `/data` (renders, cache, settings). Volume `pgdata` holds Postgres. To back up:

```bash
docker.exe run --rm -v kural_kural-data:/data -v "$PWD/backup:/backup" alpine tar czf /backup/kural-data.tgz -C /data .
docker.exe exec kural-postgres-1 pg_dump -U kural kural > backup/kural.sql
```

`make e2e` runs the full loop against a live stack. It needs `DEEPSEEK_API_KEY` or `KURAL_FAKE_LLM=1`. The timeout is 30 minutes.

## Development

Prerequisites: [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
cd apps/api && uv sync          # Python env (.venv) incl. dev tools
cd apps/web && npm install
cd apps/renderer && npm install
```

| Target         | What it does                                                          |
|----------------|-----------------------------------------------------------------------|
| `make up`      | Build and start all services                                          |
| `make down`    | Stop services                                                         |
| `make logs`    | Follow service logs                                                   |
| `make test`    | API unit tests (pytest), web and renderer type checks                 |
| `make e2e`     | Full loop against a live stack (`tests/e2e`, 30 min timeout)          |
| `make schema`  | Export the ReelDoc JSON Schema to `apps/renderer/schema/`             |
| `make migrate` | `alembic upgrade head` inside the `api` container                     |
| `make fmt`     | ruff fix + format, eslint `--fix`                                     |
| `make lint`    | ruff, mypy (strict), eslint, tsc                                      |

Unit tests never touch the network. External HTTP is mocked with `respx`. Tests that need the network are marked `@pytest.mark.network` and are deselected by default.

## Configuration

All configuration goes through `apps/api/src/kural/config.py` (`Settings`, read from env or `.env`). `.env.example` lists every key:

- **LLM**: `DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `MODEL_REASONER`, `MODEL_CHAT`
- **Infrastructure**: `DATABASE_URL` (SQLAlchemy form, `postgresql+psycopg://...`; use `Settings.psycopg_dsn` for raw psycopg or LangGraph), `REDIS_URL`, `SEARXNG_URL`, `RENDERER_URL`, `DATA_DIR`
- **Behaviour**: `AUTO_APPROVE`, `PUBLISH_DRY_RUN` (default `true`), `KURAL_FAKE_LLM`
- **Secrets and publishing**: `FERNET_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_PRIVACY_STATUS`, `IG_USER_ID`
- **Branding**: `BRAND`, `HANDLE`, `VOICE`
- **Optional**: `SEARXNG_SECRET`

## Conventions

- All commits are authored by `Gopinath`. Use conventional commit messages (`feat(m3): add planner node`). Each milestone gets its own branch (`feat/mN-<name>`) and is merged to `main` once its acceptance criteria pass.
- `README.md` is the only markdown file. Prompts live in `.j2` files.
- Every external call sits behind an interface with a fake implementation.

## Renderer

`apps/renderer` turns a reel document into a 1080×1920 MP4 at 30fps (H.264 + AAC). JSON is the contract. The multithreading sample lives at `apps/renderer/fixtures/multithreading.reel.json`. The legacy module `content/multithreading.reel.mjs` still loads and re-exports that fixture.

A Python client talks to the renderer over HTTP on port 3100:

| Method | Path | Body | Result |
|--------|------|------|--------|
| `GET` | `/health` | | `{ "status": "ok", ... }` |
| `GET` | `/patterns` | | pattern names plus a short prop summary |
| `POST` | `/render` | `{ "jobId": "...", "doc": { meta, scenes } }` | `202` `{ jobId, status: "queued" }` |
| `GET` | `/render/:jobId` | | `{ status, progress, error, outputs, urls }` |
| `POST` | `/still` | `{ "jobId": "...", "frame": 70 }` | still path for an already rendered job |
| `GET` | `/files/jobs/:jobId/...` | | `reel.mp4`, `thumb.png`, `timeline.json`, `audio/*` |

`POST /render` queues jobs one at a time. `progress` is 0–1. When `status` is `done`, the shared volume holds:

```
/data/jobs/<id>/reel.mp4
/data/jobs/<id>/thumb.png
/data/jobs/<id>/timeline.json
/data/jobs/<id>/audio/<sceneId>.wav
/data/jobs/<id>/audio/music.wav
```

The worker can read those paths directly from the `kural-data` volume. Audio URLs inside the timeline are absolute on the renderer origin, for example `http://127.0.0.1:3100/files/jobs/<id>/audio/title.wav`.

If `apps/renderer/schema/reel.schema.json` exists, `POST /render` validates `doc` with ajv. If the file is not there yet, the server logs that and skips schema validation.

Environment:

- `RENDERER_PORT` (default `3100`)
- `DATA_DIR` (default `/data`)
- `RENDERER_ORIGIN` (default `http://127.0.0.1:$RENDERER_PORT`) — Chromium fetches job audio from this origin
- `RENDER_CONCURRENCY` (default `2`) — Remotion frame concurrency. The job queue itself stays serial.

### Local studio

```bash
cd apps/renderer
npm install
npm run build          # Kokoro TTS → timeline → music for the fixture
npm run studio         # Remotion studio, driven by the fixture timeline
```

`npm run build` writes `public/studio/<slug>/` and updates `src/template/timeline.generated.json`, which studio uses as default props. Live `POST /render` jobs pass their own timeline through `inputProps`, so concurrent jobs do not share one generated file.

`REEL=short npm run build` builds another fixture. `*.reel.json` is preferred; `content/*.reel.mjs` still works.

### Content shape

```json
{
  "meta": {
    "slug": "my-topic",
    "brand": "C/",
    "handle": "@yourhandle",
    "category": "OS BASICS",
    "title": "My Topic Title",
    "hashtags": ["#tag"],
    "voice": "af_heart",
    "speed": 1.1,
    "theme": "light",
    "hook": "optional thumbnail hook"
  },
  "scenes": [
    { "id": "title", "type": "title", "narration": "...", "headline": "...", "sub": "..." }
  ]
}
```

`narration` is what Kokoro reads. Spell out acronyms (`"V S Code"`). Optional `caption` overrides the on-screen text. `type` selects a pattern from `src/template/patterns/`.

| type | purpose | key props |
|------|---------|-----------|
| `title` | hook + headline | `eyebrow`, `headline`, `sub`, `chips[]`, `hint` |
| `comparison` | two concepts side-by-side + VS | `left`, `right`, `vs` |
| `process` | several boxes → one system | `apps[]`, `osLabel` |
| `threads` | one process, many threads | `process`, `threads[]`, `shared`, `chips[]` |
| `race` | two threads → shared data → bug | `data`, `left`, `right` |
| `isolation` | one crashes, one keeps going | `crash`, `keep` |
| `keypoint` | single big takeaway | `eyebrow`, `term`, `definition` |
| `bullets` | generic list | `title`, `items[]` |
| `code` | code editor card | `lang`, `file`, `lines[]`, `highlight` |
| `cta` | follow + handle + hashtags | `kicker`, `line1`, `line2`, `follow` |
| `diagram` | nodes and edges with animated arrows | `title`, `nodes[]`, `edges[]` |
| `steps` | numbered flow | `title`, `steps[]` |
| `stat` | one big number | `value`, `label`, `caption`, `delta` |
| `table` | 2–4 column table | `title`, `columns[]`, `rows[]` |
| `quiz` | question plus reveal | `prompt`, `code`, `choices[]`, `answer`, `reveal` |
| `terminal` | typed shell lines | `title`, `lines[]` |
| `complexity` | Big-O curve chart | `title`, `highlight`, `curves[]` |
| `codeDiff` | before and after code | `before`, `after` |

Each new pattern has a fixture under `apps/renderer/fixtures/patterns/`.

Icons are referenced by name from `src/template/icons.tsx`: `spotify`, `vscode`, `chrome`, `apple`, `linux`, `windows`, `note`, `download`, `scroll`, `cpu`, `bug`, `bolt`, `check`, `x`, `shield`, `code`, `terminal`, `database`, `server`, `lock`, `globe`, `layers`, `cloud`, `box`, `alert`, `arrow`, `plus`.

To add a pattern: create the TSX component, register it in `src/template/patterns/index.ts`, and add a matching line to `server/catalog.ts`. Patterns scrub a GSAP timeline with `useSceneTimeline` and can time an animation to a spoken word with `wordLocal(scene, "word")`.

Visual identity lives in `src/template/theme.ts` and `src/template/fonts.ts`.

### Pipeline tools

- `tts(doc, jobDir)` — Kokoro, one WAV per narrated scene → `jobDir/audio/`
- `buildTimeline(doc, jobDir, options?)` — ffprobe the WAVs, lay out scenes, write `jobDir/timeline.json`. Word times are a proportional estimate unless `options.wordTimings` is passed.
- `music(timeline, jobDir)` — original sine-pad bed → `jobDir/audio/music.wav`

`options.wordTimings` uses the faster-whisper shape: scene-local `{ word, start, end }` entries under `scenes[sceneId].words`. The builder offsets those times onto the reel clock. A scene with no timings keeps the proportional estimate. The server also reads `doc.wordTimings` or `jobDir/word-timings.json` when present. `tools/align-words.mjs` can shell out to a local Whisper CLI, but that script is optional.

`meta.theme` is `light` (default, the current look) or `dark`. `meta.hook` or `meta.thumbHook` draws a bold overlay on `thumb.png`. Brand, handle, and voice stay on `meta`.

The Fastify server bundles the Remotion project once at boot and calls `@remotion/renderer` `renderMedia`. The thumbnail is a still of the title scene, with the hook overlay when one is set.

### Layout QA

```bash
cd apps/renderer
bash scripts/qa-layout.sh
bash scripts/inspect.sh out/stills/f-0070.png
```

The checker converts a still to raw RGB and reports where non-background pixels sit, including the caption band.
