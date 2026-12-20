"""Logical recovery for trusted local Kural bundles. Checksums are not signatures.

Quiesce all writers first, leaving PostgreSQL running. Never stop or start a source
service here. A restore always produces two new, detached volumes; no cutover.
"""

import argparse
import hashlib
import json
import os
import re
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from isolated import ROOT, compose, container, docker, fresh_project

RESTORE = (ROOT / "docker-compose.restore.yml").read_bytes()
IMAGE = "pgvector/pgvector:pg16"
PG = ["-U", "kural", "-d", "kural"]
TAR = ["tar", "-C", "/data", "--exclude=./cache", "--exclude=./backups", "-cf", "-", "."]
FILES = ["database.dump", "media.tar"]


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def media_manifest(stream):
    files = {}
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and ".." not in path.parts, "Unsafe media path")
            if member.isdir():
                continue
            require(member.isfile() and path.parts and str(path) not in files,
                    "Unexpected media member (link, device, duplicate or invalid file)")
            with archive.extractfile(member) as data:
                files[str(path)] = {"bytes": member.size, "sha256": digest(data)}
    return files


def sql(pg, query):
    return docker("exec", "-i", pg, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", *PG,
                  input=query.encode()).decode().splitlines()


def snapshot(pg, media):
    # Fingerprint every row, including FK and legacy logical link columns; comparing
    # counts alone would miss swapped run/project IDs or the wrong current version.
    tables = sql(pg, r"""
        SET TIME ZONE 'UTC';
        SELECT format($q$
            SELECT json_build_array(%L, count(*),
              md5(string_agg(h, '' ORDER BY h COLLATE "C")))
            FROM (SELECT md5(row_to_json(t)::text) h FROM public.%I t) s
        $q$, tablename, tablename) FROM pg_tables WHERE schemaname='public'
        \gexec
    """)
    result = {name: {"count": n, "fingerprint": h} for name, n, h in map(json.loads, tables)}
    require({"projects", "runs", "assets", "asset_versions", "media"} <= result.keys(),
            "Not a Kural Studio database")
    links = sql(pg, """
        SELECT json_build_array(
          (SELECT count(*) FROM runs r JOIN projects p ON p.id=r.project_id),
          (SELECT count(*) FROM assets a JOIN projects p ON p.id=a.project_id),
          (SELECT count(*) FROM asset_versions v JOIN assets a ON a.id=v.asset_id
             AND a.current_version=v.version),
          (SELECT count(*) FROM projects p JOIN ideas i ON i.id=p.idea_id));
    """)
    for row in sql(pg, "select json_build_array(path,size_bytes) from media;"):
        name, size = json.loads(row)
        file = media.get(name.removeprefix("/data/"))
        require(file and (not size or file["bytes"] == size), "Media reference missing or wrong size")
    return {"tables": result, "links": json.loads(links[0])}


def source(project):
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project), "Invalid source project")
    pg = container(project, "postgres")
    volume = f"{project}_kural-data"
    owner = docker("volume", "inspect", volume, "--format",
                   '{{index .Labels "com.docker.compose.project"}}').decode().strip()
    require(owner == project, "Media volume does not belong to the source project")
    require(not docker("ps", "-q", "--filter", f"volume={volume}"),
            "Stop all media volume users before backup. No services were stopped.")
    require(sql(pg, """select count(*) from pg_stat_activity where datname=current_database()
                       and pid<>pg_backend_pid() and backend_type='client backend'""") == ["0"],
            "Source database has active clients. Quiesce writers first.")
    return pg, volume


def checksums(bundle):
    result = {}
    for name in FILES:
        with (bundle / name).open("rb") as f:
            result[name] = digest(f)
    return result


def verify(bundle):
    require(bundle.is_dir() and not bundle.is_symlink(), "Expected a trusted backup directory")
    for name in [*FILES, "manifest.json"]:
        path = bundle / name
        require(path.is_file() and not path.is_symlink(), f"Missing or unsafe {name}")
    manifest = json.loads((bundle / "manifest.json").read_text())
    require(manifest["version"] == 1 and checksums(bundle) == manifest["sha256"],
            "Backup version or checksum mismatch")
    with (bundle / "media.tar").open("rb") as media:
        require(media_manifest(media) == manifest["media"], "Media manifest mismatch")
    # Parse and decompress the complete logical backup without connecting to any DB.
    with (bundle / "database.dump").open("rb") as dump:
        docker("run", "--rm", "-i", "--pull=never", "--network=none", "--entrypoint",
               "pg_restore", IMAGE, "--exit-on-error", "--file=/dev/null", stdin=dump)
    return manifest


def backup(project, bundle):
    pg, volume = source(project)
    bundle.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (bundle / "media.tar").open("xb") as stream:
        docker("run", "--rm", "--pull=never", "--network=none", "--mount",
               f"type=volume,src={volume},dst=/data,readonly", "--entrypoint", "tar",
               IMAGE, *TAR[1:], stdout=stream)
    with (bundle / "media.tar").open("rb") as stream:
        media = media_manifest(stream)
    before = snapshot(pg, media)
    with (bundle / "database.dump").open("xb") as stream:
        docker("exec", pg, "pg_dump", *PG, "-Fc", "--no-owner", "--no-acl", stdout=stream)
    require(source(project) == (pg, volume) and before == snapshot(pg, media),
            "Source changed during backup; discard this incomplete bundle")
    manifest = {"version": 1, "sha256": checksums(bundle), "media": media, "database": before}
    (bundle / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    verify(bundle)
    print(f"Verified backup: {bundle}", flush=True)


def restore(bundle, *, disposable=False):
    manifest = verify(bundle)
    project = fresh_project("restore")
    print(f"Fresh recovery project: {project}", flush=True)
    try:
        compose(project, RESTORE, "up", "-d", "--wait", "--pull", "never", "--wait-timeout", "90")
        pg = container(project, "postgres")
        media = container(project, "media")
        require(sql(pg, "select count(*) from pg_tables where schemaname='public'") == ["0"],
                "Restore target is not empty")
        require(not docker("exec", media, "ls", "-A", "/data"), "Media target is not empty")
        with (bundle / "database.dump").open("rb") as dump:
            docker("exec", "-i", pg, "pg_restore", *PG, "--no-owner", "--no-acl",
                   "--exit-on-error", "--single-transaction", stdin=dump)
        with (bundle / "media.tar").open("rb") as stream:
            docker("exec", "-i", media, "tar", "-C", "/data", "--keep-old-files",
                   "--no-same-owner", "-xf", "-", stdin=stream)
        with tempfile.TemporaryFile() as restored:
            docker("exec", media, *TAR, stdout=restored)
            restored.seek(0)
            hashes = media_manifest(restored)
        require(hashes == manifest["media"], "Restored media hashes differ")
        db = snapshot(pg, hashes)
        require(db == manifest["database"], "Restored counts, rows or links differ")
        counts = {name: values["count"] for name, values in db["tables"].items() if values["count"]}
        print(f"Verified {len(hashes)} media files, links {db['links']}, nonempty tables: {counts}")
    finally:
        # Never start application services. Only rehearsals discard restored volumes.
        compose(project, RESTORE, "down", "--timeout", "2", *(["-v"] if disposable else []))
    if not disposable:
        print(f"Detached volumes: {project}_pgdata, {project}_kural-data. No cutover performed.")


def rehearse(project, bundle):
    require(re.fullmatch(r"kural_studio_[0-9a-f]{20}", project), "Scratch only")
    backup(project, bundle)
    restore(bundle, disposable=True)
    for filename in FILES:
        path = bundle / filename
        size = path.stat().st_size
        with path.open("ab") as f:
            f.write(b"corrupt")
        try:
            verify(bundle)
        except ValueError as error:
            require("checksum mismatch" in str(error), "Unexpected verification failure")
            print(f"Rejected tampered {filename} before restore.")
        else:
            raise RuntimeError("Tamper check failed")
        with path.open("rb+") as f:
            f.truncate(size)
    manifest = bundle / "manifest.json"
    tampered = json.loads(manifest.read_text())
    tampered["media"] = {}
    manifest.write_text(json.dumps(tampered))
    try:
        verify(bundle)
    except ValueError as error:
        require("Media manifest mismatch" in str(error), "Unexpected verification failure")
        print("Rejected mismatched manifest before restore.")
    else:
        raise RuntimeError("Missing media was not detected")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    save = commands.add_parser("backup", description=__doc__)
    save.add_argument("--project", default=os.getenv("KURAL_BACKUP_PROJECT", "kural"))
    save.add_argument("--out", type=Path, default=ROOT / "backup" / datetime.now(UTC).strftime(
        "kural-%Y%m%dT%H%M%SZ"))
    load = commands.add_parser("restore", description=__doc__)
    load.add_argument("bundle", type=Path, help="Trusted logical backup directory (not a legacy tgz)")
    load.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.action == "backup":
        backup(args.project, args.out)
    elif args.verify_only:
        verify(args.bundle)
        print("Verified logical dump and media manifest.")
    else:
        restore(args.bundle)
