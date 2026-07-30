#!/usr/bin/env python3
"""Persist and validate the Codex Blog editorial pipeline.

The CLI emits JSON for every command and uses atomic writes for pipeline state.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any


CONTRACT_VERSION = "1.0"
MAX_ATTEMPTS = 3
VALID_STATUSES = {"pending", "in_progress", "passed", "blocked"}
STAGE_ARTIFACTS = {
    "news-discovery": "news-discovery.md",
    "research": "research.md",
    "fact-check": "fact-check-report.md",
    "editorial-analysis": "editorial-analysis.md",
    "seo-planning": "seo-plan.md",
    "article-writing": "article.md",
    "editorial-review": "editorial-review.md",
    "wordpress-package": "wordpress-package.md",
    "social-package": "social-package.md",
    "final-quality-gate": "final-quality-report.md",
}
STAGES = tuple(STAGE_ARTIFACTS)


class PipelineError(RuntimeError):
    """Raised when a requested pipeline operation violates the contract."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slug(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not normalized or normalized != value:
        raise PipelineError("slug must already be lowercase kebab-case")
    return normalized


def _state_path(story_dir: str | Path) -> Path:
    return Path(story_dir) / "pipeline.json"


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    if path.exists() and path.is_symlink():
        raise PipelineError(f"refusing symlink state file: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def load_pipeline(story_dir: str | Path) -> dict[str, Any]:
    path = _state_path(story_dir)
    if not path.is_file() or path.is_symlink():
        raise PipelineError(f"pipeline state not found: {path}")
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError(f"invalid pipeline state: {exc}") from exc
    if not isinstance(state, dict):
        raise PipelineError("pipeline state must be a JSON object")
    return state


def init_story(
    *,
    source: str,
    slug: str,
    output_root: str | Path,
    language: str = "auto",
    profile: str = "default",
    review_mode: str = "self",
    today: date | None = None,
) -> Path:
    """Create a new story directory and pending pipeline state."""
    if not source.strip():
        raise PipelineError("source is required")
    story_date = today or date.today()
    story_id = f"{story_date.isoformat()}-{_slug(slug)}"
    root = Path(output_root)
    story_dir = root / story_id
    if story_dir.exists():
        raise PipelineError(f"story already exists: {story_dir}")
    story_dir.mkdir(parents=True)
    created_at = _now()
    state: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "story_id": story_id,
        "source": source,
        "language": language,
        "profile": profile,
        "review_mode": review_mode,
        "created_at": created_at,
        "updated_at": created_at,
        "max_attempts": MAX_ATTEMPTS,
        "stages": [
            {
                "name": name,
                "status": "pending",
                "artifact": artifact,
                "attempts": 0,
                "updated_at": None,
            }
            for name, artifact in STAGE_ARTIFACTS.items()
        ],
        "blockers": [],
        "wordpress": {
            "post_id": None,
            "media_id": None,
            "remote_status": None,
            "published_at": None,
        },
    }
    _atomic_json(story_dir / "pipeline.json", state)
    return story_dir


def _stage_index(state: dict[str, Any], stage_name: str) -> int:
    for index, stage in enumerate(state.get("stages", [])):
        if stage.get("name") == stage_name:
            return index
    raise PipelineError(f"unknown stage: {stage_name}")


def transition(
    story_dir: str | Path,
    stage_name: str,
    status: str,
    *,
    blocker: str | None = None,
) -> dict[str, Any]:
    """Apply one legal state transition and persist it."""
    if status not in VALID_STATUSES - {"pending"}:
        raise PipelineError(f"unsupported transition target: {status}")
    story = Path(story_dir)
    state = load_pipeline(story)
    index = _stage_index(state, stage_name)
    stage = state["stages"][index]
    earlier = state["stages"][:index]
    if any(item.get("status") != "passed" for item in earlier):
        raise PipelineError("cannot run stage while an earlier stage has not passed")

    current = stage.get("status")
    if status == "in_progress":
        if current != "pending":
            raise PipelineError(f"stage must be pending, currently {current}")
        stage["status"] = "in_progress"
        stage["attempts"] = int(stage.get("attempts", 0)) + 1
    elif status == "passed":
        if current != "in_progress":
            raise PipelineError(f"stage must be in_progress, currently {current}")
        artifact = story / stage["artifact"]
        if not artifact.is_file() or artifact.stat().st_size == 0:
            raise PipelineError(f"required artifact missing or empty: {artifact.name}")
        stage["status"] = "passed"
    else:
        if current != "in_progress":
            raise PipelineError(f"stage must be in_progress, currently {current}")
        if not blocker or not blocker.strip():
            raise PipelineError("blocked transition requires a blocker")
        attempts = int(stage.get("attempts", 0))
        stage["status"] = "blocked" if attempts >= state["max_attempts"] else "pending"
        state["blockers"].append(
            {
                "stage": stage_name,
                "attempt": attempts,
                "message": blocker.strip(),
                "created_at": _now(),
            }
        )

    timestamp = _now()
    stage["updated_at"] = timestamp
    state["updated_at"] = timestamp
    _atomic_json(story / "pipeline.json", state)
    return state


def resume_story(story_dir: str | Path) -> dict[str, Any]:
    """Report the next resumable stage without mutating pipeline state."""
    state = load_pipeline(story_dir)
    for stage in state.get("stages", []):
        if stage.get("status") != "passed":
            return {
                "story_id": state.get("story_id"),
                "next_stage": stage.get("name"),
                "status": stage.get("status"),
                "attempts": stage.get("attempts", 0),
            }
    return {"story_id": state.get("story_id"), "next_stage": None, "status": "passed"}


def validate_pipeline(story_dir: str | Path) -> dict[str, Any]:
    """Validate pipeline schema, ordering, statuses, and passed artifacts."""
    story = Path(story_dir)
    state = load_pipeline(story)
    errors: list[str] = []
    stages = state.get("stages")
    if not isinstance(stages, list):
        errors.append("stages must be a list")
        stages = []
    names = [item.get("name") for item in stages if isinstance(item, dict)]
    if names != list(STAGES):
        errors.append("stage order does not match contract")
    seen_incomplete = False
    for stage in stages:
        if not isinstance(stage, dict):
            errors.append("stage entry must be an object")
            continue
        name = stage.get("name", "unknown")
        status = stage.get("status")
        if status not in VALID_STATUSES:
            errors.append(f"{name}: unknown status {status}")
            continue
        if status == "passed":
            artifact = story / str(stage.get("artifact", ""))
            if not artifact.is_file() or artifact.stat().st_size == 0:
                errors.append(f"{name}: missing artifact {artifact.name}")
            if seen_incomplete:
                errors.append(f"{name}: passed after an incomplete earlier stage")
        else:
            seen_incomplete = True
        attempts = stage.get("attempts")
        if not isinstance(attempts, int) or attempts < 0 or attempts > MAX_ATTEMPTS:
            errors.append(f"{name}: invalid attempts value")
    return {"valid": not errors, "errors": errors, "story_id": state.get("story_id")}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("source")
    init.add_argument("--slug", required=True)
    init.add_argument("--output-root", default="editorial")
    init.add_argument("--language", default="auto")
    init.add_argument("--profile", default="default")
    transition_parser = commands.add_parser("transition")
    transition_parser.add_argument("story_dir")
    transition_parser.add_argument("stage", choices=STAGES)
    transition_parser.add_argument("status", choices=("in_progress", "passed", "blocked"))
    transition_parser.add_argument("--blocker")
    for command in ("status", "resume", "validate"):
        subparser = commands.add_parser(command)
        subparser.add_argument("story_dir")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the pipeline CLI and emit one JSON object."""
    args = _parser().parse_args(argv)
    try:
        if args.command == "init":
            story = init_story(
                source=args.source,
                slug=args.slug,
                output_root=args.output_root,
                language=args.language,
                profile=args.profile,
            )
            result: dict[str, Any] = {"ok": True, "story_dir": str(story)}
        elif args.command == "transition":
            result = transition(
                args.story_dir, args.stage, args.status, blocker=args.blocker
            )
        elif args.command == "status":
            result = load_pipeline(args.story_dir)
        elif args.command == "resume":
            result = resume_story(args.story_dir)
        else:
            result = validate_pipeline(args.story_dir)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("valid", True) else 1
    except PipelineError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    sys.exit(main())
