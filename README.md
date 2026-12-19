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
open http://localhost:5173
```

On WSL2 this needs a Docker engine (Docker Desktop or a native engine). Give it at least 8 GB of memory for rendering.

If Docker Desktop's WSL integration is off for your distro, `docker` inside WSL is only a shim and prints "could not be found in this WSL 2 distro". You can either turn on integration (Settings → Resources → WSL integration) or use the Windows client: `make up COMPOSE="docker.exe compose"`. The stack uses no host bind mounts, so both work. The SearXNG settings are baked into the `searxng` image, so run `docker compose build searxng` after editing `infra/searxng/settings.yml`.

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
| `make e2e`     | Tests against a running stack (`tests/e2e`)                           |
| `make schema`  | Export the ReelDoc JSON Schema to `apps/renderer/schema/`             |
| `make migrate` | `alembic upgrade head` inside the `api` container                     |
| `make fmt`     | ruff fix + format, eslint `--fix`                                     |
| `make lint`    | ruff, mypy (strict), eslint, tsc                                      |

Unit tests never touch the network. External HTTP is mocked with `respx`. Tests that need the network are marked `@pytest.mark.network` and are deselected by default.

## Configuration

All configuration goes through `apps/api/src/kural/config.py` (`Settings`, read from env or `.env`). `.env.example` lists every key:

- **LLM**: `DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `MODEL_REASONER`, `MODEL_CHAT`
- **Infrastructure**: `DATABASE_URL` (SQLAlchemy form, `postgresql+psycopg://...`; use `Settings.psycopg_dsn` for raw psycopg or LangGraph), `REDIS_URL`, `SEARXNG_URL`, `RENDERER_URL`, `DATA_DIR`
- **Behaviour**: `AUTO_APPROVE`, `PUBLISH_DRY_RUN` (default `true`)
- **Secrets and publishing**: `FERNET_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `IG_USER_ID`
- **Branding**: `BRAND`, `HANDLE`
- **Optional**: `SEARXNG_SECRET`

## Conventions

- All commits are authored by `Gopinath`. Use conventional commit messages (`feat(m3): add planner node`). Each milestone gets its own branch (`feat/mN-<name>`) and is merged to `main` once its acceptance criteria pass.
- `README.md` is the only markdown file. Prompts live in `.j2` files.
- Every external call sits behind an interface with a fake implementation.

## Renderer template

`apps/renderer` is the original reel template: `content/<slug>.reel.mjs`, Kokoro TTS, a ffprobe timeline and a synthesized music bed. Its own notes are in `apps/renderer/README.md`, which came with the imported template; they will be folded into this README when the renderer is refactored. `npm run server` starts the Fastify service on port 3100.
