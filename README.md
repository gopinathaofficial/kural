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

## Films made by Claude and Cursor

Create (`/films`) hands a topic to Claude Code, which plans and judges, and Cursor, which builds the pieces.
You approve twice: the storyboard and the finished film.

```bash
scripts/runner.sh start     # also: stop, restart, status, logs
```

- **The runner** (`apps/api/src/kural/runner`) runs in Ubuntu, not Docker, because both tools are signed in there. It dials in to the API with `KURAL_RUNNER_TOKEN` and accepts no connections.
- **Each film** has a folder in `reels/`. The runner keeps its own record in `~/.local/share/kural-runner`, so a film carries on after a restart. The API stores a copy of the state, every step, pictures and videos.
- **The box** (`runner/box.py`): agents work inside bubblewrap. They can change only their own folder, and can't see your files, Windows drives, Docker, keys or local services. Cursor can reach only Cursor's servers.
- **Terminals:** "Take over" opens the same conversation, still boxed. The free Claude and Cursor terminals are not boxed: they are the tools themselves in this folder.
- **Settings:** `KURAL_CLAUDE_MODEL` and `KURAL_CURSOR_MODEL` in `.env` choose the models.

## Services

| Service        | Port (host)      | Notes                                                    |
|----------------|------------------|----------------------------------------------------------|
| `api`          | 8000             | FastAPI, `GET /api/health`                               |
| `worker`       | none             | `arq kural.worker.WorkerSettings`, same image as `api`   |
| `renderer`     | 127.0.0.1:3100   | Node 22, Remotion, ffmpeg, `GET /health`                 |
| `gpu-worker`   | 127.0.0.1:7000   | Local CUDA engines, `GET /health`                        |
| `browser`      | 127.0.0.1:6080, 127.0.0.1:7100 | Chromium noVNC and control, `GET /health` on 7100 |
| `public-media` | none             | Signed `/data` files on port 8090 inside the network     |
| `web`          | 5173             | nginx serving the UI, proxies `/api` to `api:8000`       |
| `postgres`     | 127.0.0.1:5433   | postgres:16, volume `pgdata`                             |
| `redis`        | 127.0.0.1:6379   | redis:7                                                  |
| `searxng`      | 127.0.0.1:8088   | `/search?q=...&format=json`                              |

`tunnel` starts only with the `publish` Compose profile. Keep `PUBLISH_DRY_RUN=true` until platform credentials exist.

Volumes:
- `pgdata` holds the Postgres data.
- `kural-data` is mounted at `/data` in `api`, `worker`, `renderer`, `gpu-worker` and `public-media`.
- `hf-cache` holds the Kokoro and Whisper model cache.
- `browser-profile` holds the Chromium session used by `browser`.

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

Postgres is published on `127.0.0.1:5433` and Redis on `127.0.0.1:6379`, for this computer only. Tests use their own throwaway services instead.

### Personal stack rebuild

The running personal `kural` images can lag this source tree. Current source includes Voice Lab profile delete, leftover sample-file cleanup, ASR CUDA 11 / cuDNN 8 library paths on `gpu-worker`, and footage loudness restore. Those fixes are not live until the personal images are rebuilt.

When you choose to refresh the personal stack, keep `PUBLISH_DRY_RUN=true` and rebuild from this repository:

```bash
docker.exe compose -p kural config
docker.exe compose -p kural up -d --build
curl http://127.0.0.1:8000/api/health
```

`docker.exe compose config` only validates the file. A rebuild recreates containers from current Dockerfiles. Do not run `docker.exe compose down -v` on project `kural` unless you intend to wipe `pgdata`, `kural-data`, `hf-cache` and `browser-profile`. Isolated `scripts/studio.py` stacks do not update the personal images.

After a rebuild, `GET /api/health` should report `gpu` and `browser`. Profile delete is `DELETE /api/voice/profiles/{id}`. Sample delete is `DELETE /api/voice/samples/{id}` and removes leftover `.src.wav`, processed WAV and preview files.

### Signing in, and the history

The first time you open the app you choose a password. All ports listen on this computer only. If you forget the password, run `docker compose exec api python -m kural.auth reset`. Set `KURAL_AUTH=0` only for throwaway stacks.

Every request gets a trace ID that follows it through jobs, model calls, tools and rendering. See it under Settings → History, at `/api/traces`, or through the `search_traces` and `get_trace` MCP tools. Traces expire after 90 days. Changes are also written to `audit_events`, which the database refuses to edit or delete. Secrets are removed before saving (`kural/telemetry/redact.py`).

An agent can read Kural with `Authorization: Bearer $KURAL_AGENT_TOKEN`. It cannot change, approve or publish anything.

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

### Modes

Keep `PUBLISH_DRY_RUN=true` until platform credentials exist. Dry-run records deliveries and makes no YouTube or Instagram calls.

| Mode | How to enable | What it does |
|------|----------------|--------------|
| Live research | `DEEPSEEK_API_KEY` set, `KURAL_FAKE_LLM=0` | DeepSeek plans, reads sources and writes drafts |
| Fake LLM | `KURAL_FAKE_LLM=1` | Canned research and script JSON. Search, fetch, render and QA still run on the personal stack |
| Fake GPU / browser / social | `KURAL_FAKE_GPU=1`, `KURAL_FAKE_BROWSER=1`, `KURAL_FAKE_SOCIAL=1` | Swap those providers for fixtures |
| Isolated scratch | `python3 scripts/studio.py …` with `docker.exe` | Disposable Compose project, synthetic seed, fake LLM, cached `kural-renderer:dev`, local Kokoro copy, `PUBLISH_DRY_RUN=true`. App services stay on an internal network. The renderer also joins egress so Chromium can load template fonts. Does not use the personal `kural` volumes |

`GET /api/health/live` reports process liveness. `GET /api/health/ready` requires Postgres and Redis, and reports GPU as optional. `GET /api/health` also checks SearXNG, renderer, GPU and browser; a missing optional service makes that payload `degraded`.

### Data backup and recovery

Named volume `kural-data` holds `/data` (renders, cache, settings). Volume `pgdata` holds Postgres. Use the logical backup tools. Stop writers before a personal backup. Restore always writes two new detached volumes and does not cut over.

```bash
# Isolated rehearsal: seed a scratch stack, refuse an unquiesced backup,
# restore into fresh volumes, then reject tampered dump/media/manifest files.
KURAL_DOCKER=docker.exe python3 scripts/studio.py rehearse

# Personal library. Quiesce api, worker, renderer and other /data users first.
KURAL_DOCKER=docker.exe python3 scripts/recovery.py backup --project kural --out backup/kural-YYYYMMDDTHHMMSSZ
KURAL_DOCKER=docker.exe python3 scripts/recovery.py restore backup/kural-YYYYMMDDTHHMMSSZ
```

`scripts/backup.sh` and `scripts/restore.sh` wrap the same recovery commands.

### Verification

From the repository root, with `docker.exe` on WSL:

```bash
npm run typecheck --workspace kural-web
npm run lint --workspace kural-web
npm run build --workspace kural-web
cd apps/api && uv run python ../../scripts/generate_contracts.py
cd apps/api && uv run pytest tests/unit/test_studio_creation.py tests/unit/test_studio_milestones.py tests/unit/test_studio_api_gaps.py tests/unit/test_studio_delivery.py tests/unit/test_studio_contracts.py

KURAL_DOCKER=docker.exe python3 scripts/studio.py rehearse
KURAL_DOCKER=docker.exe python3 scripts/studio.py test      # studio-real journeys, including POST-07 freeze
KURAL_DOCKER=docker.exe python3 scripts/studio.py capture   # M2 screenshots; does not approve baselines
```

`make e2e` runs the full loop against a live personal stack. It needs `DEEPSEEK_API_KEY` or `KURAL_FAKE_LLM=1`. The timeout is 30 minutes. Do not point studio-real tests at the personal `kural` Compose project.

Isolated `studio.py test` currently covers NAV-01, IDEA-02, RENDER-09, POST-07, EDIT-04 and MEDIA-05. POST-07 schedules the rendered seed reel as a dry run, saves a newer revision, and asserts the delivery still references the frozen revision. EDIT-04 rewrites one hook and keeps the other scenes. MEDIA-05 edits, saves, reopens and exports every asset kind, then inspects the decoded PNG, PDF, MP4 or text files.

### Known limitations

- Isolated scratch stacks include the cached renderer and a copied Kokoro model, but still have no SearXNG, GPU or browser. Health stays degraded. Fake LLM research can finish, and reel/carousel renders can write real MP4 and PNG files. The renderer needs outbound font access; API, worker and web stay internal.
- Fake LLM reports in scratch runs can omit `key_facts`, so claim-level citation buttons are absent even when source excerpts open.
- `KURAL_FAKE_LLM=1` is a fixture path. Live DeepSeek, SearXNG, YouTube, Instagram, X and LinkedIn behaviour need a separate opt-in check.
- GPU voice clone, local ASR and image engines need a GPU worker. Isolated scratch stacks set `KURAL_FAKE_GPU=1` and have no GPU service, so M6 stays blocked. Host CUDA can allocate locally, but that is not a voice-clone or listening check. Missing word alignment is unmeasured.
- Visual baselines stay unapproved until a human review of the M2 captures. Screenshot tests supplement that review.
- Live posting stays off while `PUBLISH_DRY_RUN=true`. Untested live integrations remain blocked.
- Migrated web types are generated from FastAPI OpenAPI (`scripts/generate_contracts.py`). Dry-run worker-race and lost-acceptance reconciliation have unit coverage. Live adapters, M6 human listening review, and M8 live inbox sync remain unverified.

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

Database tests run only against the throwaway database: `eval "$(scripts/test-db.sh up)"`, then `scripts/test-db.sh down`. They are skipped otherwise, and never touch the personal library.

Unit tests never touch the network. External HTTP is mocked with `respx`. Tests that need the network are marked `@pytest.mark.network` and are deselected by default.

## Configuration

All configuration goes through `apps/api/src/kural/config.py` (`Settings`, read from env or `.env`). `.env.example` lists every key:

- **LLM**: `DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `MODEL_REASONER`, `MODEL_CHAT`
- **Infrastructure**: `DATABASE_URL` (SQLAlchemy form, `postgresql+psycopg://...`; use `Settings.psycopg_dsn` for raw psycopg or LangGraph), `REDIS_URL`, `SEARXNG_URL`, `RENDERER_URL`, `GPU_URL`, `BROWSER_CDP_URL`, `BROWSER_CONTROL_URL`, `PUBLIC_MEDIA_SECRET`, `DATA_DIR`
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

`npm run build` writes `public/studio/<slug>/` and updates `apps/renderer/src/timeline.generated.json`, which studio uses as default props. Live `POST /render` jobs pass their own timeline through `inputProps`, so concurrent jobs do not share one generated file.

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

`narration` is what Kokoro reads. Spell out acronyms (`"V S Code"`). Optional `caption` overrides the on-screen text. `type` selects a pattern from `packages/templates/src/patterns/`.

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
| metaphor | procedural diagram from primitives | title, elements[], moves[] |

Each new pattern has a fixture under `apps/renderer/fixtures/patterns/`.

Icons are referenced by name from `packages/templates/src/icons.tsx`: `spotify`, `vscode`, `chrome`, `apple`, `linux`, `windows`, `note`, `download`, `scroll`, `cpu`, `bug`, `bolt`, `check`, `x`, `shield`, `code`, `terminal`, `database`, `server`, `lock`, `globe`, `layers`, `cloud`, `box`, `alert`, `arrow`, `plus`.

To add a pattern: create the TSX component, register it in `packages/templates/src/patterns/index.ts`, and add a matching line to `apps/renderer/server/catalog.ts`. Patterns scrub a GSAP timeline with `useSceneTimeline` and can time an animation to a spoken word with `wordLocal(scene, "word")`.

Visual identity lives in `packages/templates/src/theme.ts` and `packages/templates/src/fonts.ts`.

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
