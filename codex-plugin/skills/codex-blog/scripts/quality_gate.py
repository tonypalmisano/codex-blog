#!/usr/bin/env python3
"""Run the blocking Codex Blog final editorial quality gate."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import tempfile
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


SCRIPT_DIR = Path(__file__).resolve().parent


def _load_hero_module():
    spec = importlib.util.spec_from_file_location("codex_blog_hero", SCRIPT_DIR / "hero.py")
    if not spec or not spec.loader:
        raise RuntimeError("unable to load Codex Blog hero validator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hero = _load_hero_module()


REQUIRED_ARTIFACTS = (
    "news-discovery.md",
    "research.md",
    "fact-check-report.md",
    "editorial-analysis.md",
    "seo-plan.md",
    "article.md",
    "editorial-review.md",
    "wordpress-package.md",
    "social-package.md",
)
WORDPRESS_FIELDS = {
    "title",
    "slug",
    "excerpt",
    "meta_description",
    "focus_keyphrase",
    "categories",
    "tags",
    "author",
}
SOCIAL_PLATFORMS = {"linkedin", "x", "threads", "facebook"}
FORBIDDEN_FOOTERS = ("agricidaniel", "ai marketing hub")
LINK_PATTERN = re.compile(r"\[[^\]]+\]\((https://[^)\s]+)\)", re.IGNORECASE)


def _read_json(path: Path) -> tuple[dict[str, Any], str | None]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, str(exc)
    return (value, None) if isinstance(value, dict) else ({}, "payload must be an object")


def _word_count(markdown: str) -> int:
    text = re.sub(r"```.*?```", " ", markdown, flags=re.DOTALL)
    text = re.sub(r"\[[^\]]+\]\([^)]+\)", " ", text)
    text = re.sub(r"[#*_>`~-]", " ", text)
    return len(re.findall(r"\b[\w'-]+\b", text, flags=re.UNICODE))


def _check(passed: bool, detail: str, value: Any = None) -> dict[str, Any]:
    result = {"passed": bool(passed), "detail": detail}
    if value is not None:
        result["value"] = value
    return result


def _external_analyzer(article: Path) -> dict[str, Any]:
    """Use the upstream analyzer when running inside the fork; degrade portably."""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "scripts" / "analyze_blog.py"
        if not candidate.is_file() or candidate == Path(__file__).resolve():
            continue
        try:
            spec = importlib.util.spec_from_file_location("codex_blog_upstream_analyzer", candidate)
            if not spec or not spec.loader:
                break
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            result = module.analyze_file(str(article))
            return {"available": True, "score": result.get("score", {}).get("total")}
        except Exception as exc:  # Diagnostic adapter must never bypass hard checks.
            return {"available": False, "warning": f"analyzer failed: {exc}"}
    return {"available": False, "warning": "upstream analyzer not installed"}


def _atomic_text(path: Path, text: str) -> None:
    if path.exists() and path.is_symlink():
        raise ValueError(f"refusing symlink report: {path}")
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".quality.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _report(result: dict[str, Any]) -> str:
    lines = [
        "# Final Quality Report",
        "",
        f"**Status:** {'PASSED' if result['passed'] else 'BLOCKED'}",
        "",
        "## Checks",
        "",
    ]
    for name, check in result["checks"].items():
        marker = "PASS" if check["passed"] else "FAIL"
        lines.append(f"- **{name}**: {marker} - {check['detail']}")
    lines.extend(["", "## Analyzer", "", f"`{json.dumps(result['analyzer'], sort_keys=True)}`", ""])
    return "\n".join(lines)


def run_gate(story_dir: str | Path, *, minimum_words: int = 1500) -> dict[str, Any]:
    """Evaluate all blocking checks and write the final Markdown report."""
    story = Path(story_dir)
    checks: dict[str, dict[str, Any]] = {}
    missing = [name for name in REQUIRED_ARTIFACTS if not (story / name).is_file()]
    checks["required_artifacts"] = _check(not missing, "all stage artifacts present" if not missing else f"missing: {', '.join(missing)}")

    article_path = story / "article.md"
    article = article_path.read_text(encoding="utf-8") if article_path.is_file() else ""
    words = _word_count(article)
    checks["minimum_words"] = _check(words >= minimum_words, f"requires at least {minimum_words} words", words)

    research_path = story / "research.md"
    research = research_path.read_text(encoding="utf-8") if research_path.is_file() else ""
    research_links = LINK_PATTERN.findall(research)
    primary_label = bool(re.search(r"primary sources?|fonti primarie", research, re.IGNORECASE))
    checks["primary_sources"] = _check(primary_label and bool(research_links), "research identifies linked primary sources", len(research_links))
    article_links = LINK_PATTERN.findall(article)
    primary_hosts = {urlparse(url).hostname for url in research_links}
    cited_hosts = {urlparse(url).hostname for url in article_links}
    inline_ok = bool(article_links) and bool(primary_hosts & cited_hosts)
    checks["inline_citations"] = _check(inline_ok, "article links inline to at least one researched primary source", len(article_links))

    perspective = bool(re.search(r"^##\s+(My Take|Beyond the Headlines|What This Means Next)\s*$", article, re.MULTILINE | re.IGNORECASE))
    checks["original_perspective"] = _check(perspective, "article includes a near-end original perspective section")

    review_path = story / "editorial-review.md"
    review = review_path.read_text(encoding="utf-8") if review_path.is_file() else ""
    review_dimensions = (
        "clarity", "seo", "e-e-a-t", "logical consistency", "ai writing cliches",
        "overuse of lists", "unsupported claims", "sensationalism",
    )
    review_ok = all(re.search(rf"{re.escape(label)}\s*:\s*\d+\s*/\s*10", review, re.IGNORECASE) for label in review_dimensions)
    checks["editorial_review"] = _check(review_ok, "review scores all required dimensions")

    wordpress, wp_error = _read_json(story / "wordpress-payload.json")
    missing_wp = sorted(field for field in WORDPRESS_FIELDS if not wordpress.get(field))
    checks["wordpress_metadata"] = _check(not wp_error and not missing_wp, "WordPress payload complete" if not missing_wp else f"missing: {', '.join(missing_wp)}")

    social, social_error = _read_json(story / "social-payload.json")
    missing_social = sorted(platform for platform in SOCIAL_PLATFORMS if not social.get(platform))
    normalized = {re.sub(r"\s+", " ", str(social.get(platform, "")).strip().lower()) for platform in SOCIAL_PLATFORMS}
    distinct = not social_error and not missing_social and len(normalized) == len(SOCIAL_PLATFORMS)
    checks["distinct_social_posts"] = _check(distinct, "four platform-specific social posts" if distinct else "social posts are missing or duplicated")

    hero_result = hero.validate_hero(story)
    checks["hero"] = _check(hero_result["valid"], "generated 1200x630 raster hero is valid" if hero_result["valid"] else "; ".join(hero_result["errors"]))

    generated_files = [path for path in story.iterdir() if path.is_file() and path.suffix.lower() in {".md", ".json"}]
    footer_hits: list[str] = []
    for path in generated_files:
        text = path.read_text(encoding="utf-8", errors="replace").lower()
        if any(term in text for term in FORBIDDEN_FOOTERS):
            footer_hits.append(path.name)
    checks["forbidden_footer"] = _check(not footer_hits, "no forbidden promotional footer" if not footer_hits else f"found in: {', '.join(footer_hits)}")

    result = {
        "passed": all(check["passed"] for check in checks.values()),
        "checks": checks,
        "analyzer": _external_analyzer(article_path) if article_path.is_file() else {"available": False},
    }
    _atomic_text(story / "final-quality-report.md", _report(result))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story_dir")
    parser.add_argument("--minimum-words", type=int, default=1500)
    args = parser.parse_args(argv)
    result = run_gate(args.story_dir, minimum_words=args.minimum_words)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
