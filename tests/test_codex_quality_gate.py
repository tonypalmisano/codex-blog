from __future__ import annotations

import importlib.util
import json
import struct
import zlib
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    ROOT
    / "codex-plugin"
    / "skills"
    / "codex-blog"
    / "scripts"
    / "quality_gate.py"
)
STAGE_FILES = (
    "news-discovery.md",
    "research.md",
    "fact-check-report.md",
    "editorial-analysis.md",
    "seo-plan.md",
    "editorial-review.md",
    "wordpress-package.md",
    "social-package.md",
)


def _load_module():
    spec = importlib.util.spec_from_file_location("codex_quality_gate", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _png(path: Path, width: int = 1200, height: int = 630) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    row = b"\x00" + (b"\x20\x40\x60" * width)
    payload = b"\x89PNG\r\n\x1a\n"
    payload += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    payload += chunk(b"IDAT", zlib.compress(row * height, 9))
    payload += chunk(b"IEND", b"")
    path.write_bytes(payload)


def _valid_story(tmp_path: Path) -> Path:
    story = tmp_path / "2026-07-30-tested-story"
    story.mkdir()
    for filename in STAGE_FILES:
        (story / filename).write_text(f"# {filename}\n\nValidated content.\n", encoding="utf-8")

    primary = "https://www.sec.gov/files/example-report.pdf"
    (story / "research.md").write_text(
        f"# Research\n\n## Primary sources\n\n- [Official filing]({primary})\n",
        encoding="utf-8",
    )
    paragraphs = [
        "This verified development matters because capital structure changes who bears risk "
        f"according to the [official filing]({primary})."
    ]
    paragraphs.extend(
        "The technology is real, while its financing model deserves separate scrutiny. "
        "Evidence, incentives, uncertainty, and consequences must be evaluated together."
        for _ in range(190)
    )
    article = (
        "# The Hidden Constraint Behind the AI Boom\n\n"
        + "\n\n".join(paragraphs)
        + "\n\n## My Take\n\nI think the next constraint will be capital discipline, not demand.\n"
    )
    (story / "article.md").write_text(article, encoding="utf-8")
    (story / "editorial-review.md").write_text(
        "# Review\n\nClarity: 9/10\nSEO: 8/10\nE-E-A-T: 9/10\n"
        "Logical consistency: 9/10\nAI writing cliches: 9/10\n"
        "Overuse of lists: 10/10\nUnsupported claims: 9/10\nSensationalism: 9/10\n",
        encoding="utf-8",
    )
    wordpress = {
        "title": "The Hidden Constraint Behind the AI Boom",
        "slug": "hidden-constraint-ai-boom",
        "excerpt": "A critical analysis of the capital structure behind AI infrastructure.",
        "meta_description": "How capital, private credit and repayment risk shape the AI infrastructure boom.",
        "focus_keyphrase": "AI infrastructure financing",
        "categories": ["Artificial Intelligence"],
        "tags": ["AI", "Finance", "Data centers"],
        "author": "Tonino Palmisano",
    }
    (story / "wordpress-payload.json").write_text(json.dumps(wordpress), encoding="utf-8")
    social = {
        "linkedin": "AI demand is real. The financing chain behind it deserves equal attention. Full analysis.",
        "x": "The AI boom may hit a capital constraint before a compute constraint. Here is why.",
        "threads": "Everyone is watching GPUs. I am watching who funds the data centers and who gets repaid.",
        "facebook": "My new analysis looks beyond AI demand and examines the financing structure carrying the boom.",
    }
    (story / "social-payload.json").write_text(json.dumps(social), encoding="utf-8")
    _png(story / "hero.png")
    hero = {
        "file": "hero.png",
        "prompt": "Editorial metaphor: a data center resting on bonds and credit contracts.",
        "alt_text": "Data center built on a foundation of bonds and credit documents",
        "caption": "AI infrastructure increasingly depends on complex financing chains.",
        "description": "Original editorial illustration for an analysis of AI infrastructure financing.",
        "source": "generated",
    }
    (story / "hero.json").write_text(json.dumps(hero), encoding="utf-8")
    return story


@pytest.fixture
def gate():
    return _load_module()


def test_valid_story_passes_and_writes_report(tmp_path: Path, gate) -> None:
    story = _valid_story(tmp_path)
    result = gate.run_gate(story, minimum_words=1500)

    assert result["passed"] is True
    assert result["checks"]["minimum_words"]["value"] >= 1500
    assert (story / "final-quality-report.md").is_file()


@pytest.mark.parametrize(
    ("mutation", "failed_check"),
    [
        ("short", "minimum_words"),
        ("no_inline_citation", "inline_citations"),
        ("incomplete_wordpress", "wordpress_metadata"),
        ("duplicate_social", "distinct_social_posts"),
        ("forbidden_footer", "forbidden_footer"),
    ],
)
def test_gate_rejects_editorial_contract_failures(
    tmp_path: Path, gate, mutation: str, failed_check: str
) -> None:
    story = _valid_story(tmp_path)
    if mutation == "short":
        (story / "article.md").write_text("# Short\n\nToo short.", encoding="utf-8")
    elif mutation == "no_inline_citation":
        text = (story / "article.md").read_text(encoding="utf-8")
        (story / "article.md").write_text(
            text.replace("[official filing](https://www.sec.gov/files/example-report.pdf)", "official filing"),
            encoding="utf-8",
        )
    elif mutation == "incomplete_wordpress":
        payload = json.loads((story / "wordpress-payload.json").read_text(encoding="utf-8"))
        payload.pop("meta_description")
        (story / "wordpress-payload.json").write_text(json.dumps(payload), encoding="utf-8")
    elif mutation == "duplicate_social":
        payload = json.loads((story / "social-payload.json").read_text(encoding="utf-8"))
        payload = dict.fromkeys(payload, "Same copy on every platform")
        (story / "social-payload.json").write_text(json.dumps(payload), encoding="utf-8")
    else:
        with (story / "article.md").open("a", encoding="utf-8") as handle:
            handle.write("\nAI Marketing Hub\n")

    result = gate.run_gate(story)
    assert result["passed"] is False
    assert result["checks"][failed_check]["passed"] is False


def test_gate_rejects_missing_or_invalid_hero(tmp_path: Path, gate) -> None:
    story = _valid_story(tmp_path)
    (story / "hero.png").write_bytes(b"not an image")
    result = gate.run_gate(story)
    assert result["passed"] is False
    assert result["checks"]["hero"]["passed"] is False


def test_gate_rejects_unsafe_hero_filename(tmp_path: Path, gate) -> None:
    story = _valid_story(tmp_path)
    unsafe = story / "hero\nheader.png"
    (story / "hero.png").replace(unsafe)
    metadata = json.loads((story / "hero.json").read_text(encoding="utf-8"))
    metadata["file"] = unsafe.name
    (story / "hero.json").write_text(json.dumps(metadata), encoding="utf-8")

    result = gate.run_gate(story)
    assert result["passed"] is False
    assert "filename" in result["checks"]["hero"]["detail"]
