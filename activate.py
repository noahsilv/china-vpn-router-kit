"""Install a built policy for a Linux Mihomo service. Run on the service host."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

FILES = ("direct-domains.txt", "direct-ipv4.txt")


def check_memory(profile, meminfo=Path("/proc/meminfo")):
    minimum = {"compact": 32768, "full": 153600}[profile]
    for line in meminfo.read_text().splitlines():
        if line.startswith("MemAvailable:") and int(line.split()[1]) >= minimum:
            return
    raise RuntimeError(f"need at least {minimum} KiB MemAvailable before loading {profile}")


def point(root, name, target):
    pending = root / (name + ".new")
    if pending.is_symlink():
        pending.unlink()
    pending.symlink_to(target, target_is_directory=True)
    pending.replace(root / name)


def managed_link(root, name):
    link = root / name
    if link.is_symlink():
        target = os.readlink(link)
        if len(target) != 66 or not target.startswith("g-") or any(
                c not in "0123456789abcdef" for c in target[2:]) or not link.is_dir():
            raise ValueError(f"unexpected {name} target")
        return target
    if link.exists():
        raise ValueError(f"{name} must be a project-managed symlink")
    return None


def activate(bundle, root, reload_service):
    import fcntl
    root.mkdir(mode=0o755, parents=True, exist_ok=True)
    with (root / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old = managed_link(root, "current")
        previous = managed_link(root, "previous")
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage = Path(tmp)
            identity = hashlib.sha256()
            with zipfile.ZipFile(bundle) as archive:
                if archive.getinfo("manifest.json").file_size > 8192:
                    raise ValueError("oversized manifest")
                manifest = json.loads(archive.read("manifest.json"))
                profile = manifest["profile"]
                check_memory(profile)
                for name in FILES:
                    limit = 24 * 1024 * 1024
                    if profile == "compact" and name == "direct-domains.txt":
                        limit = 8192
                    if not 0 < archive.getinfo(name).file_size <= limit:
                        raise ValueError(f"invalid size for {name}")
                    with archive.open(name) as src, (stage / name).open("wb") as dest:
                        shutil.copyfileobj(src, dest, length=65536)
                    digest = hashlib.sha256()
                    with (stage / name).open("rb") as src:
                        for chunk in iter(lambda: src.read(65536), b""):
                            digest.update(chunk)
                    if digest.hexdigest() != manifest["files_sha256"][name]:
                        raise ValueError(f"checksum mismatch for {name}")
                    identity.update(digest.digest())
                    (stage / name).chmod(0o644)
            target = "g-" + identity.hexdigest()
            if old == target:
                print("Mihomo policy unchanged")
                return
            generation = root / target
            if not generation.exists():
                # Keep TemporaryDirectory responsible only for its own path.
                payload = stage / "publish"
                payload.mkdir(mode=0o755)
                for name in FILES:
                    (stage / name).replace(payload / name)
                payload.replace(generation)
            check_memory(profile)
            point(root, "current", target)
            try:
                subprocess.run(reload_service, check=True)
            except BaseException:
                if old:
                    point(root, "current", old)
                    subprocess.run(reload_service, check=True)
                else:
                    (root / "current").unlink()
                raise
            if old:
                point(root, "previous", old)
            if previous and previous not in {old, target}:
                # Remove only our known payload, never recursively delete a directory.
                for name in FILES:
                    (root / previous / name).unlink(missing_ok=True)
                with contextlib.suppress(OSError):
                    (root / previous).rmdir()
            print(f"Mihomo policy active: {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("reload_service", nargs=argparse.REMAINDER,
                        help="command that validates, reloads and checks the running service")
    opts = parser.parse_args()
    if not opts.reload_service:
        parser.error("provide the service reload command")
    activate(opts.bundle, opts.root, opts.reload_service)
