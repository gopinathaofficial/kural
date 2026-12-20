"""Offline studio: python3 scripts/studio.py {before,test,capture,rehearse}.

Requires cached kural-api:dev, kural-web:dev and kural-renderer:dev runtimes,
pgvector:pg16, redis:7, the checkout's npm dependencies, a local Kokoro cache
and Playwright Chromium. No pulls or host mounts.
"""

import argparse
import io
import json
import os
import shutil
import socketserver
import subprocess
import tarfile
import tempfile
import threading
from pathlib import Path

from isolated import DOCKER, ROOT, compose, container, docker, fresh_project

STACK = (ROOT / "docker-compose.studio.yml").read_bytes()
# Original pre-revamp HEAD. A later checkout must never overwrite M0 with new UI.
BEFORE = "f805021ef2012dcfa11a4eae1fe45b5c28ed25ac"
SOURCES = [
    "apps/api/src", "apps/api/alembic", "apps/api/alembic.ini", "apps/api/pyproject.toml",
    "apps/web/src", "apps/web/public", "apps/web/index.html", "apps/web/package.json",
    "apps/web/vite.config.ts", "packages/templates/src", "packages/templates/package.json",
]
KOKORO = (ROOT / "apps/renderer/node_modules/@huggingface/transformers/.cache"
          / "onnx-community")
KOKORO_MODEL = KOKORO / "Kokoro-82M-v1.0-ONNX" / "onnx" / "model_quantized.onnx"
KOKORO_DEST = "/app/apps/renderer/node_modules/@huggingface/transformers/.cache"


def stage(tmp, commit):
    if commit:
        archive = subprocess.check_output(["git", "archive", commit, "--", *SOURCES], cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(tmp, filter="data")
    else:
        files = subprocess.check_output(
            ["git", "ls-files", "-coz", "--exclude-standard", "--", *SOURCES], cwd=ROOT)
        for name in files.decode().split("\0"):
            if name and (ROOT / name).is_file():
                if (ROOT / name).is_symlink() or Path(name).name.startswith(".env"):
                    raise ValueError(f"Unsafe scratch input: {name}")
                (tmp / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, tmp / name)


def build_web(tmp, project, commit):
    web = tmp / "apps/web"
    for sub in ["apps/web", "packages/templates"]:
        if (ROOT / sub / "node_modules").is_dir():
            (tmp / sub / "node_modules").symlink_to(ROOT / sub / "node_modules")
    # Resolve workspace exports from the staged revision, not the working tree.
    (tmp / "node_modules/@kural").mkdir(parents=True)
    (tmp / "node_modules/@kural/templates").symlink_to(tmp / "packages/templates")
    env = {k: v for k, v in os.environ.items() if not k.startswith("VITE_")}
    subprocess.run(["node", "--input-type=module", "-e",
                    'import {build} from "vite"; await build({envDir:false,logLevel:"warn"})'],
                   env=env, cwd=web, check=True)
    dist = web / "dist"
    (dist / "__studio.json").write_text(json.dumps({"project": project, "commit": commit}))
    (dist / "nginx.conf").write_text("""
events {}
http {
    include /etc/nginx/mime.types;
    # Offline replacement for the external search provider and its linked document.
    server {
        listen 8080;
        location = /search {
            default_type application/json;
            return 200 '{"results":[{"url":"http://web:8080/reference","title":"Test reference",
                         "content":"Use a stable operation ID to deduplicate retries."}]}';
        }
        location = /reference {
            default_type text/html;
            return 200 '<!doctype html><html><head><title>Test reference</title></head>
              <body><article><h1>Deduplicating retries</h1>
              <p>Use a stable operation ID to deduplicate retries.
              A durable record links requests to results.</p><p>Replaying a request with the
              same key returns the previous result without repeating the operation.</p>
              </article></body></html>';
        }
    }
    server {
        listen 127.0.0.1:5173;
        root /studio;
        location /api/ {
            proxy_pass http://api:8000;
            proxy_buffering off;
        }
        location / { try_files $uri /index.html; }
    }
}
""")
    return dist


def copy_into(cid, src):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as tar:
        tar.add(src, arcname=".")
    docker("exec", "-i", cid, "tar", "-xf", "-", input=data.getvalue())


def seed_kokoro(project):
    if not KOKORO_MODEL.is_file() or KOKORO_MODEL.is_symlink():
        raise RuntimeError("Local Kokoro cache is missing; isolated renderer cannot download models")
    renderer = container(project, "renderer")
    docker("exec", renderer, "mkdir", "-p", KOKORO_DEST)
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as tar:
        tar.add(KOKORO, arcname="onnx-community")
    docker("exec", "-i", renderer, "tar", "-xf", "-", "-C", KOKORO_DEST, input=data.getvalue())
    docker("exec", renderer, "test", "-f",
           f"{KOKORO_DEST}/onnx-community/Kokoro-82M-v1.0-ONNX/onnx/model_quantized.onnx")


class Relay(socketserver.BaseRequestHandler):
    """Forward loopback to the isolated web service even on WSL without published ports."""

    # Chromium opens several connections in parallel. Serialize only the CLI startup
    # handshake: simultaneous Windows interop launches can exhaust WSL vsock accepts.
    starting = threading.Lock()

    def connect(self):
        with self.starting:
            proc = subprocess.Popen(
                [DOCKER, "exec", "-i", self.server.web, "sh", "-ec",
                 "echo ready; exec nc 127.0.0.1 5173"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                bufsize=0,
            )
            if proc.stdout.readline() != b"ready\n":
                proc.kill()
                proc.wait()
                raise ConnectionError("Could not start isolated web relay")
            return proc

    def handle(self):
        with self.connect() as proc:
            def send():
                try:
                    while data := self.request.recv(65536):
                        proc.stdin.write(data)
                except OSError:
                    pass
                finally:
                    proc.stdin.close()

            threading.Thread(target=send, daemon=True).start()
            try:
                while data := proc.stdout.read(65536):
                    self.request.sendall(data)
            except OSError:
                proc.terminate()


def playwright(project, mode, extra):
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Relay) as server:
        server.daemon_threads = True
        server.web = container(project, "web")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        env = dict(os.environ, KURAL_STUDIO_PROJECT=project, KURAL_STUDIO_MODE=mode,
                   KURAL_STUDIO_URL=f"http://127.0.0.1:{server.server_address[1]}",
                   KURAL_DOCKER=DOCKER)
        browsers = env.get("PLAYWRIGHT_BROWSERS_PATH")
        if browsers and not Path(browsers).exists():
            env.pop("PLAYWRIGHT_BROWSERS_PATH", None)
        cmd = ["npm", "run", "test:e2e", "--workspace", "kural-web", "--",
               "--project=studio-real", *extra]
        try:
            return subprocess.run(cmd, env=env, cwd=ROOT).returncode
        finally:
            server.shutdown()


def run(project, tmp, mode, extra):
    commit = None
    if mode == "before":
        commit = BEFORE
        print(f"Before capture of {commit}", flush=True)
    stage(tmp, commit)
    if mode != "rehearse":
        dist = build_web(tmp, project, commit)
    compose(project, STACK, "up", "-d", "--pull", "never", "--wait", "--wait-timeout", "180")
    seed_kokoro(project)
    api = container(project, "api")
    copy_into(api, tmp / "apps/api")
    docker("exec", api, "alembic", "upgrade", "head", stdout=None)
    docker("exec", "-i", api, "python", "-", input=(ROOT / "scripts/studio_seed.py").read_bytes())
    if mode == "rehearse":
        from recovery import rehearse, source

        try:
            source(project)
        except ValueError as error:
            if "Stop all media volume users" not in str(error):
                raise
            print("Refused backup while scratch writers were attached.", flush=True)
        else:
            raise RuntimeError("Unquiesced project was not refused")
        compose(project, STACK, "stop", "--timeout", "2", "worker", "api", "web", "renderer")
        return rehearse(project, tmp / "backup")
    docker("exec", api, "touch", "ready")
    docker("exec", api, "python", "-c", """
import time, urllib.request
for _ in range(90):
    try:
        urllib.request.urlopen("http://127.0.0.1:8000/api/health/live", timeout=2)
        break
    except OSError:
        time.sleep(.5)
else:
    raise SystemExit("Isolated API unavailable")
""")
    web = container(project, "web")
    copy_into(web, dist)
    docker("exec", web, "touch", "ready")
    docker("exec", web, "sh", "-ec", "command -v nc; for i in 1 2 3 4 5; do "
           "wget -qO- http://127.0.0.1:5173/__studio.json && exit; sleep 1; done; exit 1")
    if mode == "test":
        worker = container(project, "worker")
        copy_into(worker, tmp / "apps/api")
        docker("exec", worker, "touch", "ready")
    code = playwright(project, mode, extra)
    if code and mode == "test":
        docker("logs", worker, stdout=None)
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["before", "test", "capture", "rehearse"])
    options, rest = parser.parse_known_args()
    project = fresh_project("studio")
    print(f"Using {project}", flush=True)
    output = ROOT / "test-results"
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        try:
            raise SystemExit(run(project, Path(scratch), options.mode, rest))
        finally:
            compose(project, STACK, "down", "-v", "--timeout", "2")
