"""Small Docker CLI bridge; never infer the project from cwd, .env or Compose env."""

import os
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCKER = os.getenv("KURAL_DOCKER") or shutil.which("docker.exe") or "docker"


def docker(*args, **kwargs):
    kwargs.setdefault("stdout", subprocess.PIPE)
    return subprocess.run([DOCKER, *args], check=True, **kwargs).stdout


def containers(project, service=None):
    filters = ["--filter", f"label=com.docker.compose.project={project}"]
    if service:
        filters.extend(["--filter", f"label=com.docker.compose.service={service}"])
    return docker("ps", "-aq", "--no-trunc", *filters).decode().split()


def container(project, service):
    ids = containers(project, service)
    if len(ids) != 1:
        raise ValueError(f"Expected one {service} container for {project}")
    return ids[0]


def fresh_project(kind):
    project = f"kural_{kind}_{secrets.token_hex(10)}"
    if (containers(project) or docker("volume", "ls", "-q", "--filter", f"name={project}")
            or docker("network", "ls", "-q", "--filter", f"name={project}")):
        raise ValueError("Project already exists; refusing to reuse resources")
    return project


def compose(project, definition, *args):
    if not re.fullmatch(r"kural_(studio|restore)_[0-9a-f]{20}", project):
        raise ValueError("Not an isolated project")
    env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}
    env["COMPOSE_DISABLE_ENV_FILE"] = "1"
    with tempfile.TemporaryDirectory() as cwd:
        docker("compose", "-p", project, "-f", "-", *args, cwd=cwd, input=definition,
               env=env, stdout=None)
