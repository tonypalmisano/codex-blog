#!/usr/bin/env python3
"""Check for a newer Claude Blog release and report overlapping files as JSON."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


MAX_RESPONSE_BYTES = 1024 * 1024
HTTP_TIMEOUT = 15
SEMVER = re.compile(
    r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)


class CheckerError(RuntimeError):
    """Raised when release metadata or local Git state cannot be inspected."""


def version_key(tag: str) -> tuple[Any, ...]:
    """Return a comparison key implementing the relevant SemVer precedence."""
    match = SEMVER.fullmatch(tag)
    if not match:
        raise CheckerError(f"tag is not a semantic version: {tag}")
    major, minor, patch = (int(match.group(index)) for index in range(1, 4))
    prerelease = match.group(4)
    if prerelease is None:
        return major, minor, patch, 1, ()
    identifiers = tuple(
        (0, int(value)) if value.isdigit() else (1, value)
        for value in prerelease.split(".")
    )
    return major, minor, patch, 0, identifiers


def build_report(
    *,
    repository: str,
    integrated_tag: str,
    latest_tag: str,
    upstream_files: list[str],
    local_files: list[str],
) -> dict[str, Any]:
    """Build the stable machine-readable release report."""
    update = version_key(latest_tag) > version_key(integrated_tag)
    upstream = sorted(set(upstream_files)) if update else []
    local = sorted(set(local_files))
    overlaps = sorted(set(upstream) & set(local))
    return {
        "repository": repository,
        "integrated_tag": integrated_tag,
        "latest_tag": latest_tag,
        "update_available": update,
        "upstream_changed_files": upstream,
        "local_changed_files": local,
        "overlapping_files": overlaps,
        "risk": "overlap" if overlaps else ("isolated" if update else "current"),
        "auto_merge": False,
    }


def latest_release(repository: str) -> str:
    """Read the latest stable tag from the official GitHub Releases API."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise CheckerError("invalid GitHub repository name")
    url = f"https://api.github.com/repos/{repository}/releases/latest"
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "codex-blog-upstream-checker/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
            final = urllib.parse.urlparse(response.geturl())
            if final.scheme != "https" or final.hostname != "api.github.com":
                raise CheckerError("GitHub API redirected to an untrusted host")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except (urllib.error.URLError, TimeoutError) as exc:
        raise CheckerError(f"GitHub release check failed: {exc}") from exc
    if len(raw) > MAX_RESPONSE_BYTES:
        raise CheckerError("GitHub release response exceeds size limit")
    try:
        payload = json.loads(raw.decode("utf-8"))
        return str(payload["tag_name"])
    except (json.JSONDecodeError, UnicodeDecodeError, KeyError) as exc:
        raise CheckerError("GitHub release response is invalid") from exc


def _git_lines(root: Path, *arguments: str) -> list[str]:
    result = subprocess.run(
        ["git", *arguments],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise CheckerError(result.stderr.strip() or "Git command failed")
    return [line for line in result.stdout.splitlines() if line]


def _tag_exists(root: Path, tag: str) -> bool:
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    return result.returncode == 0


def public_runtime_files(runtime_root: str | Path) -> list[str]:
    """List files that would enter a future public package."""
    root = Path(runtime_root)
    return sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())


def check_repository(
    root: str | Path,
    *,
    config_path: str | Path | None = None,
    latest_tag: str | None = None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    config_file = Path(config_path) if config_path else root / "codex-plugin" / "upstream.json"
    try:
        config = json.loads(config_file.read_text(encoding="utf-8"))
        repository = str(config["repository"])
        integrated = str(config["integrated_tag"])
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        raise CheckerError(f"invalid upstream config: {exc}") from exc
    latest = latest_tag or latest_release(repository)
    local_files = _git_lines(root, "diff", "--name-only", f"{integrated}...HEAD")
    upstream_files: list[str] = []
    candidate_fetched = _tag_exists(root, latest)
    if version_key(latest) > version_key(integrated) and candidate_fetched:
        upstream_files = _git_lines(root, "diff", "--name-only", f"{integrated}..{latest}")
    report = build_report(
        repository=repository,
        integrated_tag=integrated,
        latest_tag=latest,
        upstream_files=upstream_files,
        local_files=local_files,
    )
    report["candidate_tag_fetched"] = candidate_fetched
    if report["update_available"] and not candidate_fetched:
        report["warning"] = "latest tag is not fetched; overlap analysis is incomplete"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--config")
    parser.add_argument("--latest-tag")
    args = parser.parse_args(argv)
    try:
        report = check_repository(args.root, config_path=args.config, latest_tag=args.latest_tag)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except CheckerError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    sys.exit(main())
