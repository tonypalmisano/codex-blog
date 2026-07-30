from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "codex-plugin" / "tools" / "check_upstream_release.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("check_upstream_release", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_same_release_reports_no_update() -> None:
    checker = _load_module()
    report = checker.build_report(
        repository="AgriciDaniel/claude-blog",
        integrated_tag="v2.1.1",
        latest_tag="v2.1.1",
        upstream_files=[],
        local_files=["codex-plugin/skills/codex-blog/SKILL.md"],
    )
    assert report["update_available"] is False
    assert report["overlapping_files"] == []


def test_new_release_reports_only_exact_overlaps() -> None:
    checker = _load_module()
    report = checker.build_report(
        repository="AgriciDaniel/claude-blog",
        integrated_tag="v2.1.1",
        latest_tag="v2.2.0",
        upstream_files=["AGENTS.md", "skills/blog/SKILL.md", "README.md"],
        local_files=["AGENTS.md", "codex-plugin/skills/codex-blog/SKILL.md"],
    )
    assert report["update_available"] is True
    assert report["overlapping_files"] == ["AGENTS.md"]
    assert report["risk"] == "overlap"


def test_prerelease_and_invalid_tags_are_handled() -> None:
    checker = _load_module()
    assert checker.version_key("v2.2.0-rc.1") < checker.version_key("v2.2.0")
    try:
        checker.version_key("latest")
    except checker.CheckerError as exc:
        assert "semantic version" in str(exc)
    else:
        raise AssertionError("invalid tag accepted")


def test_runtime_is_confined_to_codex_plugin() -> None:
    checker = _load_module()
    files = checker.public_runtime_files(ROOT / "codex-plugin")
    assert files
    assert all("tonino" not in path.lower() for path in files)
    assert all(not path.endswith(("BRAND.md", "VOICE.md")) for path in files)

