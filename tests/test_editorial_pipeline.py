from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    ROOT
    / "codex-plugin"
    / "skills"
    / "codex-blog"
    / "scripts"
    / "editorial_pipeline.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location("editorial_pipeline", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def pipeline():
    return _load_module()


def test_init_creates_ordered_pending_pipeline(tmp_path: Path, pipeline) -> None:
    story = pipeline.init_story(
        source="https://example.com/report",
        slug="ai-capital",
        output_root=tmp_path,
        language="en",
        profile="tonino-blog",
        today=date(2026, 7, 30),
    )

    state = json.loads((story / "pipeline.json").read_text(encoding="utf-8"))
    assert story == tmp_path / "2026-07-30-ai-capital"
    assert state["contract_version"] == "1.0"
    assert state["source"] == "https://example.com/report"
    assert state["review_mode"] == "self"
    assert [item["name"] for item in state["stages"]] == list(pipeline.STAGES)
    assert {item["status"] for item in state["stages"]} == {"pending"}
    assert state["wordpress"]["post_id"] is None


def test_init_rejects_duplicate_story_slug(tmp_path: Path, pipeline) -> None:
    kwargs = {
        "source": "https://example.com/report",
        "slug": "same-story",
        "output_root": tmp_path,
        "today": date(2026, 7, 30),
    }
    pipeline.init_story(**kwargs)
    with pytest.raises(pipeline.PipelineError, match="already exists"):
        pipeline.init_story(**kwargs)


def test_transition_blocks_skips_and_missing_artifacts(tmp_path: Path, pipeline) -> None:
    story = pipeline.init_story(
        source="https://example.com/report",
        slug="ordered-story",
        output_root=tmp_path,
        today=date(2026, 7, 30),
    )

    with pytest.raises(pipeline.PipelineError, match="earlier stage"):
        pipeline.transition(story, "research", "in_progress")

    pipeline.transition(story, "news-discovery", "in_progress")
    with pytest.raises(pipeline.PipelineError, match="artifact"):
        pipeline.transition(story, "news-discovery", "passed")

    (story / "news-discovery.md").write_text("# Verified news\n", encoding="utf-8")
    state = pipeline.transition(story, "news-discovery", "passed")
    assert state["stages"][0]["status"] == "passed"
    assert pipeline.resume_story(story)["next_stage"] == "research"


def test_third_failed_attempt_blocks_story(tmp_path: Path, pipeline) -> None:
    story = pipeline.init_story(
        source="https://example.com/report",
        slug="blocked-story",
        output_root=tmp_path,
        today=date(2026, 7, 30),
    )

    for attempt in range(1, 4):
        pipeline.transition(story, "news-discovery", "in_progress")
        state = pipeline.transition(
            story,
            "news-discovery",
            "blocked",
            blocker=f"missing evidence {attempt}",
        )
        if attempt < 3:
            assert state["stages"][0]["status"] == "pending"

    assert state["stages"][0]["status"] == "blocked"
    assert state["stages"][0]["attempts"] == 3
    assert state["blockers"][-1]["message"] == "missing evidence 3"


def test_validate_rejects_unknown_status_and_missing_artifact(tmp_path: Path, pipeline) -> None:
    story = pipeline.init_story(
        source="https://example.com/report",
        slug="invalid-story",
        output_root=tmp_path,
        today=date(2026, 7, 30),
    )
    path = story / "pipeline.json"
    state = json.loads(path.read_text(encoding="utf-8"))
    state["stages"][0]["status"] = "passed"
    path.write_text(json.dumps(state), encoding="utf-8")

    report = pipeline.validate_pipeline(story)
    assert report["valid"] is False
    assert any("news-discovery.md" in error for error in report["errors"])

    state["stages"][0]["status"] = "complete"
    path.write_text(json.dumps(state), encoding="utf-8")
    report = pipeline.validate_pipeline(story)
    assert any("unknown status" in error for error in report["errors"])

