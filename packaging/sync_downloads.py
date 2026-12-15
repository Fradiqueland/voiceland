"""Publish the latest stable Voiceland build under permanent download URLs.

Run from the root of the official clone with Python 3.12, git and gh.
Only immutable snapshots in downloads/vX.Y.Z matching GitHub's latest
release are eligible. No checkout or execution of the binaries is needed.
"""
import hashlib
import io
import json
import re
import subprocess
import time
import zipfile
from pathlib import Path

REPO = "Fradiqueland/voiceland"
INSTALLER = "Voiceland-Windows-x64-Setup.exe"
ARCHIVE = INSTALLER.removesuffix(".exe") + ".zip"
UPDATE = "Voiceland-Update.zip"
FEED = "Voiceland-Update.json"
FILES = {
    UPDATE,
    INSTALLER,
    "Voiceland-Windows-x64-Portable.zip",
    "Voiceland-Linux-x86_64.tar.gz",
    "Voiceland-macOS-Universal.zip",
    "Voiceland-Tutorial.pdf",
    "Voiceland-Guides-10-Languages.zip",
}


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data)


def release():
    tag = subprocess.check_output(
        ["gh", "api", f"repos/{REPO}/releases/latest", "--jq", ".tag_name"],
        text=True,
    ).strip()
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise SystemExit(f"Unexpected release tag: {tag!r}")
    return tag


def verify(commit):
    entries = git("ls-tree", commit).decode().splitlines()
    if any(not entry.startswith("100644 blob ") for entry in entries):
        raise SystemExit("Expected only ordinary files")
    if {entry.split("\t")[1] for entry in entries} != FILES | {"SHA256SUMS.txt"}:
        raise SystemExit("Missing or unexpected files in the download branch")
    lines = git("show", f"{commit}:SHA256SUMS.txt").decode("ascii").splitlines()
    if len(lines) != len(FILES):
        raise SystemExit("Unexpected manifest length")
    for name in sorted(FILES):
        payload = git("show", f"{commit}:{name}")
        if not payload or f"{hashlib.sha256(payload).hexdigest()}  {name}" not in lines:
            raise SystemExit(f"Invalid file or SHA-256: {name}")
        print(f"Verified {name}")


def download_tree(source,tag):
    """Add the installer ZIP to latest without changing the release snapshot."""
    update = git("show", f"{source}:{UPDATE}")
    version = tag.removeprefix('v')
    with zipfile.ZipFile(io.BytesIO(update)) as z:
        if f"VERSION='{version}'" not in z.read('start.py').decode().splitlines():
            raise SystemExit('Mismatched application version')
        if z.testzip() or 'app/releases.py' not in z.namelist():
            raise SystemExit('Incomplete application archive')
        portable = git("show", f"{source}:Voiceland-Windows-x64-Portable.zip")
        with zipfile.ZipFile(io.BytesIO(portable)) as w:
            expected = {p.removeprefix('Voiceland/') for p in w.namelist()
                        if p.startswith('Voiceland/app/')}
            expected.update(('start.py','setup_models.py','README.md','requirements.txt'))
            if set(z.namelist()) != expected or any(
                    z.read(name) != w.read('Voiceland/'+name) for name in expected):
                raise SystemExit('Application update does not match the desktop build')
    feed = json.dumps(dict(format=1,version=version,commit=source,size=len(update),
                           sha256=hashlib.sha256(update).hexdigest()),sort_keys=True).encode()+b'\n'
    installer = git("show", f"{source}:{INSTALLER}")
    # Reuse the snapshot timestamp so reruns produce the same archive.
    timestamp = int(git("show", "-s", "--format=%ct", source))
    info = zipfile.ZipInfo(INSTALLER, time.gmtime(timestamp)[:6])
    info.create_system = 0  # Windows
    info.external_attr = 0x20  # ordinary archive file
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(info, installer, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(buffer) as archive:
        if archive.namelist() != [INSTALLER] or archive.read(INSTALLER) != installer:
            raise SystemExit("Installer ZIP verification failed")
    package = buffer.getvalue()
    manifest = git("show", f"{source}:SHA256SUMS.txt").rstrip(b"\r\n")
    manifest += f"\n{hashlib.sha256(package).hexdigest()}  {ARCHIVE}\n".encode("ascii")
    manifest += f"{hashlib.sha256(feed).hexdigest()}  {FEED}\n".encode("ascii")
    entries = [line for line in git("ls-tree", source).splitlines(keepends=True)
               if not line.endswith(b"\tSHA256SUMS.txt\n")]
    for name, payload in ((ARCHIVE, package), (FEED,feed), ("SHA256SUMS.txt", manifest)):
        blob = git("hash-object", "-w", "--stdin", data=payload).decode().strip()
        entries.append(f"100644 blob {blob}\t{name}\n".encode("ascii"))
    return git("mktree", data=b"".join(entries)).decode().strip()


def main():
    if not Path(".git").exists():
        raise SystemExit("Run in the repository root")
    remote = git("remote", "get-url", "--push", "origin").decode().strip()
    if remote.removesuffix(".git") not in (f"https://github.com/{REPO}", f"git@github.com:{REPO}"):
        raise SystemExit("Unexpected push destination")
    tag = release()
    ref = f"refs/heads/downloads/{tag}"
    channel = "refs/heads/latest"
    git("fetch", "--no-tags", "origin", ref, channel)
    commits = {line.split()[1]: line.split()[0] for line in
               git("ls-remote", "--refs", "origin", ref, channel).decode().splitlines()}
    source, current = commits[ref], commits[channel]
    verify(source)
    tree = download_tree(source,tag)
    if tree == git("rev-parse", current + "^{tree}").decode().strip():
        print(f"Downloads already match {tag}")
        return
    if release() != tag:
        raise SystemExit("A new release appeared during verification. Run again.")
    # Keep a linear download history even when build snapshots have no parent.
    commit = git("commit-tree", tree, "-p", current, "-m", f"Publish downloads for {tag}").decode().strip()
    git("push", "origin", f"{commit}:{channel}")
    print(f"Updated downloads to {tag}")


if __name__ == "__main__":
    main()
