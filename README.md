# Kural Studio

Kural is a local, YouTube-Studio-style creator suite for the Gopinath tech brand. It researches a topic across the web, Reddit, GitHub, Hacker News, and logged-in X and LinkedIn sessions, then writes and renders reels, carousels, posts, threads, and blogs. Voice Lab clones a consented local voice on the RTX 4070 SUPER. The editor and auto-editor cut footage. The calendar, publish queue, analytics, inbox, and copilot close the loop. Everything runs in Docker on this machine.

The product UI is **Kural Studio**. Every generated output is branded **Gopinath** (`@gopinath`, mark `G/`). The default narration voice is male Kokoro `am_michael` until a cloned profile is set as default.

## Features

1. Brand kit and template studio, with caption presets, intro/outro, and watermark.
2. Multi-source research hub and trend radar with an Ideas kanban.
3. Browser research agent and session vault for X and LinkedIn.
4. Voice Lab: recorder, denoise, clip QA, Chatterbox enroll/synthesize, emotion profiles.
5. Reel editor with Remotion Player, scene list, and render progress.
6. AI auto-editor for raw footage, plus long-to-shorts.
7. Content studio pack: reel, carousel, image post, X thread, LinkedIn, YouTube long, blog.
8. Post and carousel designer, stills, PDF decks, and thumbnails.
9. Calendar, publish queue, and dry-run or live publishing to Instagram, YouTube, X, and LinkedIn.
10. Analytics, performance memory, engagement inbox, knowledge base, and copilot with MCP tools.

## Requirements

- Windows with WSL2 Ubuntu.
- Docker Desktop with WSL integration and GPU support.
- NVIDIA driver that can run CUDA 12.x containers.
- 16 GB RAM or more (23 GB is available in this WSL setup).
- RTX 4070 SUPER or another NVIDIA GPU with about 12 GB VRAM for local clone, ASR, and image engines.

Always use `docker.exe` and `docker.exe compose`. The `docker` binary inside WSL is a stub.

## Quick start

```bash
cp .env.example .env          # fill DEEPSEEK_API_KEY and FERNET_KEY; never commit .env
docker.exe compose up -d --build
curl http://127.0.0.1:8000/api/health
```

Open the studio at [http://127.0.0.1:5173](http://127.0.0.1:5173). The API is at [http://127.0.0.1:8000](http://127.0.0.1:8000). noVNC for browser logins is at [http://127.0.0.1:6080](http://127.0.0.1:6080).

`KURAL_FAKE_LLM=1` runs research and packs without DeepSeek. `KURAL_FAKE_GPU=1`, `KURAL_FAKE_BROWSER=1`, and `KURAL_FAKE_SOCIAL=1` swap GPU, browser, and social calls for fixtures. `PUBLISH_DRY_RUN=true` records posts without calling platform APIs.

Makefile shortcuts (they call `docker.exe compose`):

| Target | What it does |
|---|---|
| `make up` | Build and start the stack |
| `make up-publish` | Start with the Cloudflare publish tunnel profile |
| `make up-llm` | Start with the optional Ollama profile |
| `make down` | Stop services without wiping volumes |
| `make logs` | Follow logs |
| `make test` | API, web, renderer, and GPU unit gates |
| `make test-gpu` | Real GPU tests, serialized with `flock /tmp/kural-gpu.lock` |
| `make e2e` | Golden-path and stack e2e against a live compose project |
| `make smoke` | Playwright studio smoke and axe checks |
| `make backup` / `make restore` | Volume and Postgres backup |
| `make schema` | Re-export reel and asset JSON Schemas |
| `make migrate` | `alembic upgrade head` in the api container |
| `make fmt` | Ruff and ESLint autofix |

Postgres stays on the compose network only. Host port 5432 is not published.

## GPU check

```bash
docker.exe run --rm --gpus all nvidia/cuda:12.6.0-base-ubuntu24.04 nvidia-smi
```

The listing must include the 4070 SUPER. Then:

```bash
curl http://127.0.0.1:7000/health
curl http://127.0.0.1:7000/status
```

`/status` lists the voice, embed, asr, vision, and image engines.

## First-run model downloads

The first real GPU job downloads weights into the `hf-cache` volume:

| Model | Approximate size |
|---|---|
| Chatterbox | about 2 GB |
| WhisperX large-v3-turbo | about 1.6 GB |
| FLUX.1-schnell | about 12 GB bf16 weights on disk, quantized at load |
| bge-small-en-v1.5 | about 130 MB |
| ECAPA speaker encoder | about 80 MB |
| DeepFilterNet | about 30 MB |

If FLUX weights are gated, the image engine falls back to SDXL-Turbo.

## Connecting accounts

Redirect URIs are local. Keep `PUBLISH_DRY_RUN=true` until the apps exist.

**Meta / Instagram.** Create a Meta app, add Instagram Graph API, and use a Business or Creator account linked to a Page. Set `IG_APP_ID`, `IG_APP_SECRET`, and `IG_USER_ID`. Redirect: `http://localhost:8000/api/auth/instagram/callback`.

**Google / YouTube.** Enable YouTube Data API v3, create a Web OAuth client, add yourself as a test user. Set `YT_CLIENT_ID` and `YT_CLIENT_SECRET`. Redirect: `http://localhost:8000/api/auth/youtube/callback`. Uploads default to `YT_PRIVACY_STATUS=private`.

**X.** Create an X developer app with OAuth 2.0 PKCE. Set `X_CLIENT_ID` and `X_CLIENT_SECRET`. Redirect: `http://localhost:8000/api/auth/x/callback`.

**LinkedIn.** Create a LinkedIn app with Share on LinkedIn and Sign In. Set `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET`. Redirect: `http://localhost:8000/api/auth/linkedin/callback`.

Tokens are Fernet-encrypted in Postgres. Connect accounts from **Connections**.

## Browser logins

Open [http://127.0.0.1:6080](http://127.0.0.1:6080) and sign in to X and LinkedIn in the noVNC Chromium session. The profile lives only in the `browser-profile` volume. Research and inbox fallbacks reuse that session.

These sites' terms of service may restrict automated browsing. Use the session for your own account, keep `BROWSER_ALLOW_POSTING=false` unless you explicitly want the posting fallback, and expect selectors to drift when the sites change their DOM.

## Voice cloning

1. Open **Voice Lab**.
2. Record in a quiet room, 15-20 cm from the mic.
3. Capture 18 clips across the six emotions when you can; the golden path accepts 6 fixture clips.
4. Confirm the consent note: the voice is yours and cloning stays local.
5. Set the cloned profile as default. Reel renders then use prebuilt Chatterbox audio instead of Kokoro.

## Publishing with the tunnel

Instagram image, carousel, and story posts need a public HTTPS URL. Start the publish profile:

```bash
docker.exe compose --profile publish up -d
```

The tunnel writes the current public base URL under `/data/tunnel/url`. If the tunnel is down, image publish fails with a clear "start the publish profile" message. Reels can still upload through the resumable path.

## Copilot and MCP

Open **Copilot** in the studio header, or press Ctrl+K and jump to a page. The copilot can create a project, generate a pack, and schedule an asset. The same tools are exposed over MCP:

```bash
cd apps/api && uv run python -m kural.mcp.server
```

## Backup and restore

```bash
make backup
make restore ARCHIVE=backup/kural-<timestamp>.tgz
```

`scripts/backup.sh` dumps Postgres, then archives `kural-data` (excluding `/data/backups` and `/data/cache`), `pgdata`, and `browser-profile`. Restore reverses that archive. Never run `docker.exe compose down -v` on the `kural` project unless you intend to wipe those volumes.

## Troubleshooting

- **`docker` vs `docker.exe`.** Inside WSL, `docker` is a stub. Use `docker.exe` and `docker.exe compose`.
- **Bind mounts.** Docker Desktop cannot bind-mount the WSL filesystem for these images. Code is copied into images; data lives in named volumes.
- **VRAM out of memory.** The GPU manager evicts the least-recently-used engine and retries once at a smaller batch or resolution, then fails the job with a clear error. Close other CUDA apps if FLUX and Chatterbox cannot share the 12 GB card.
- **X selector drift.** All X and LinkedIn selectors live in one `SELECTORS` dict. If a live extract returns empty, update that dict. Fixture HTML keeps unit tests green.
- **Alembic.** `make migrate` runs `alembic upgrade head`. Revisions `0002_studio` and `0003_copilot` chain from `0001_m6_pipeline`.

## Architecture

```mermaid
flowchart LR
  web[Web_Studio_UI] -->|REST and SSE| api[FastAPI_api]
  api --> pg[(Postgres_pgvector)]
  api --> redis[(Redis)]
  redis --> worker[Worker_arq]
  worker --> searx[SearXNG]
  worker --> connectors[Connectors]
  worker -->|"CDP 9223"| browser[Browser_Chromium_noVNC]
  worker --> deepseek[DeepSeek_API]
  worker -->|"HTTP 7000"| gpu[GPU_Worker]
  worker -->|"HTTP 3100"| renderer[Renderer]
  gpu --> data[(kural_data)]
  renderer --> data
  worker --> social[IG_YT_X_LinkedIn_APIs]
  social -->|fetch signed media| tunnel[Cloudflared_tunnel]
  tunnel --> pubmedia[Public_media_8090]
  pubmedia --> data
  web -->|"iframe 6080"| browser
```

Services: `api`, `worker`, `renderer`, `gpu-worker`, `browser`, `web`, `postgres`, `redis`, `searxng`, plus optional `public-media`, `tunnel`, and `ollama`. Volumes: `pgdata`, `kural-data`, `hf-cache`, `browser-profile`, `ollama-models`.
