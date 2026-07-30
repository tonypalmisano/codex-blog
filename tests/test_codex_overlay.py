from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CANONICAL = ROOT / "codex-plugin" / "skills" / "codex-blog"
DISCOVERY = ROOT / ".agents" / "skills" / "codex-blog"
PROFILE = ROOT / ".agents" / "skills" / "tonino-blog"


def _frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"\A---\n(?P<body>.*?)\n---\n", text, re.DOTALL)
    assert match, "SKILL.md must start with YAML frontmatter"
    result: dict[str, str] = {}
    for line in match.group("body").splitlines():
        if line and not line.startswith((" ", "\t")) and ":" in line:
            key, value = line.split(":", 1)
            result[key.strip()] = value.strip()
    return result


def test_codex_skill_is_canonical_and_repo_discoverable() -> None:
    skill = CANONICAL / "SKILL.md"
    assert skill.is_file()
    assert DISCOVERY.is_symlink()
    assert DISCOVERY.resolve() == CANONICAL.resolve()


def test_codex_skill_has_portable_frontmatter() -> None:
    text = (CANONICAL / "SKILL.md").read_text(encoding="utf-8")
    frontmatter = _frontmatter(text)
    assert frontmatter["name"] == "codex-blog"
    assert frontmatter["description"].startswith("Use when")
    assert set(frontmatter) <= {
        "name",
        "description",
        "argument-hint",
        "license",
        "compatibility",
        "metadata",
    }


def test_codex_overlay_has_no_claude_tool_or_install_assumptions() -> None:
    forbidden = ("WebSearch", "WebFetch", "Task tool", "~/.claude", "$HOME/.claude")
    offenders: list[str] = []
    for path in CANONICAL.rglob("*"):
        if not path.is_file() or path.suffix not in {".md", ".py", ".json", ".toml"}:
            continue
        text = path.read_text(encoding="utf-8")
        if any(term in text for term in forbidden):
            offenders.append(str(path.relative_to(ROOT)))
    assert not offenders


def test_tonino_skill_is_a_thin_private_profile() -> None:
    text = (PROFILE / "SKILL.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 120
    assert "codex-blog" in text
    assert "profile.toml" in text
    assert (PROFILE / "profile.toml").is_file()
    assert not (PROFILE / "templates" / "pipeline").exists()


def test_public_runtime_does_not_include_private_profile() -> None:
    runtime_files = [path.relative_to(ROOT) for path in (ROOT / "codex-plugin").rglob("*")]
    assert all("tonino" not in str(path).lower() for path in runtime_files)
    assert all(path.name not in {"BRAND.md", "VOICE.md"} for path in runtime_files)
