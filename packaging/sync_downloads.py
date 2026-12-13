"""Publish the latest stable Voiceland build under permanent download URLs.

Run from the root of the official clone with Python 3.12, git and gh.
Only immutable snapshots in downloads/vX.Y.Z matching GitHub's latest
release are eligible. No checkout or execution of the binaries is needed.
"""
import hashlib
import re
import subprocess
from pathlib import Path

REPO = "Fradiqueland/voiceland"
FILES = {
    "Voiceland-Windows-x64-Setup.exe",
    "Voiceland-Windows-x64-Portable.zip",
    "Voiceland-Linux-x86_64.tar.gz",
    "Voiceland-macOS-Universal.zip",
    "Voiceland-Tutorial.pdf",
    "Voiceland-Guides-10-Languages.zip",
}


def git(*args):
    return subprocess.check_output(["git", *args])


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
    tree = git("rev-parse", source + "^{tree}").decode().strip()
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
