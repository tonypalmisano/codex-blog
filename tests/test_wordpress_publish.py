from __future__ import annotations

import base64
import importlib.util
import json
import struct
import zlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    ROOT
    / "codex-plugin"
    / "skills"
    / "codex-blog"
    / "scripts"
    / "wordpress_publish.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location("wordpress_publish", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _png(path: Path) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    row = b"\x00" + (b"\x11\x22\x33" * 1200)
    data = b"\x89PNG\r\n\x1a\n"
    data += chunk(b"IHDR", struct.pack(">IIBBBBB", 1200, 630, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(row * 630, 9))
    data += chunk(b"IEND", b"")
    path.write_bytes(data)


def _story(tmp_path: Path, *, post_id: int | None = None) -> Path:
    story = tmp_path / "story"
    story.mkdir()
    (story / "article.md").write_text(
        "# Title\n\nA [source](https://example.com) with <script>alert(1)</script> "
        '<a href="javascript:alert(1)" onclick="bad()">unsafe</a>.',
        encoding="utf-8",
    )
    payload = {
        "title": "A Strong Editorial Title",
        "seo_title": "AI Financing Explained",
        "slug": "ai-financing-explained",
        "excerpt": "A concise excerpt.",
        "meta_description": "A precise search description of the financing structure behind AI infrastructure.",
        "focus_keyphrase": "AI infrastructure financing",
        "categories": ["Artificial Intelligence"],
        "tags": ["AI", "Finance"],
        "author": "Tonino Palmisano",
    }
    (story / "wordpress-payload.json").write_text(json.dumps(payload), encoding="utf-8")
    _png(story / "hero.png")
    (story / "hero.json").write_text(
        json.dumps(
            {
                "file": "hero.png",
                "prompt": "A symbolic data center on credit contracts",
                "alt_text": "Data center on credit contracts",
                "caption": "The financing beneath AI infrastructure.",
                "description": "Generated editorial hero image.",
                "source": "generated",
            }
        ),
        encoding="utf-8",
    )
    state = {
        "wordpress": {
            "post_id": post_id,
            "media_id": None,
            "remote_status": None,
            "published_at": None,
        }
    }
    (story / "pipeline.json").write_text(json.dumps(state), encoding="utf-8")
    return story


@pytest.fixture
def wp():
    return _load_module()


def test_config_requires_https_and_complete_credentials(wp) -> None:
    with pytest.raises(wp.WordPressError, match="HTTPS"):
        wp.WordPressConfig("http://example.com", "editor", "secret")
    with pytest.raises(wp.WordPressError, match="required"):
        wp.WordPressConfig("https://example.com", "", "secret")
    with pytest.raises(wp.WordPressError, match="query or fragment"):
        wp.WordPressConfig("https://example.com?redirect=https://evil.example", "editor", "secret")


def test_markdown_conversion_sanitizes_active_content(wp) -> None:
    html = wp.markdown_to_safe_html(
        '# Heading\n\n<script>alert(1)</script><a href="javascript:bad" onclick="bad()">link</a>'
    )
    lowered = html.lower()
    assert "<h1>Heading</h1>" in html
    assert "script" not in lowered
    assert "onclick" not in lowered
    assert "javascript:" not in lowered


def test_doctor_authenticates_without_exposing_secret(wp) -> None:
    calls = []

    def transport(method, url, headers, body, timeout, max_bytes):
        calls.append((method, url, headers, timeout, max_bytes))
        return wp.HTTPResponse(200, {}, {"id": 7, "name": "Editor"})

    config = wp.WordPressConfig("https://example.com", "editor", "top secret")
    client = wp.WordPressClient(config, transport=transport)
    result = client.doctor()
    token = base64.b64encode(b"editor:top secret").decode("ascii")
    assert calls[0][2]["Authorization"] == f"Basic {token}"
    assert calls[0][3] == wp.HTTP_TIMEOUT
    assert calls[0][4] == wp.MAX_RESPONSE_BYTES
    assert result == {"ok": True, "user_id": 7, "name": "Editor"}
    assert "top secret" not in json.dumps(result)


def test_error_redaction_removes_credentials(wp) -> None:
    config = wp.WordPressConfig("https://example.com", "editor-user", "top secret")
    message = "request failed for editor-user with top secret"
    redacted = wp.redact_secrets(message, config)
    assert "editor-user" not in redacted
    assert "top secret" not in redacted
    assert "[redacted]" in redacted


def test_local_payloads_and_article_must_be_bounded_regular_files(tmp_path: Path, wp) -> None:
    outside = tmp_path / "outside.md"
    outside.write_text("outside", encoding="utf-8")
    article = tmp_path / "article.md"
    article.symlink_to(outside)
    with pytest.raises(wp.WordPressError, match="symlink"):
        wp.read_local_text(article, max_bytes=100)

    payload = tmp_path / "payload.json"
    payload.write_text('{"value":"' + ("x" * 100) + '"}', encoding="utf-8")
    with pytest.raises(wp.WordPressError, match="size limit"):
        wp.read_local_text(payload, max_bytes=20)


def test_new_post_is_verified_as_draft_before_publish(tmp_path: Path, wp) -> None:
    story = _story(tmp_path)
    calls: list[tuple[str, str, dict | None]] = []
    post = {"id": 22, "slug": "ai-financing-explained", "status": "draft", "featured_media": 10}

    def transport(method, url, headers, body, timeout, max_bytes):
        payload = json.loads(body.decode()) if body and headers.get("Content-Type") == "application/json" else None
        calls.append((method, url, payload))
        path = urlparse(url).path
        query = parse_qs(urlparse(url).query)
        if path.endswith("/posts") and method == "GET":
            return wp.HTTPResponse(200, {}, [])
        if path.endswith("/categories") and method == "GET":
            return wp.HTTPResponse(200, {}, [{"id": 3, "name": "Artificial Intelligence"}])
        if path.endswith("/tags") and method == "GET":
            return wp.HTTPResponse(200, {}, [{"id": 4 if query["search"][0] == "AI" else 5, "name": query["search"][0]}])
        if path.endswith("/media"):
            return wp.HTTPResponse(201, {}, {"id": 10})
        if path.endswith("/media/10"):
            return wp.HTTPResponse(200, {}, {"id": 10})
        if path.endswith("/posts") and method == "POST":
            assert payload["status"] == "draft"
            assert payload["aioseo_meta_data"]["title"] == "AI Financing Explained"
            return wp.HTTPResponse(201, {}, dict(post))
        if path.endswith("/posts/22") and method == "GET":
            return wp.HTTPResponse(200, {}, dict(post))
        if path.endswith("/posts/22") and method == "POST":
            post.update(payload)
            return wp.HTTPResponse(200, {}, dict(post))
        raise AssertionError((method, url, payload))

    client = wp.WordPressClient(
        wp.WordPressConfig("https://example.com", "editor", "secret"),
        transport=transport,
    )
    result = client.publish(story, gate_runner=lambda _: {"passed": True})

    assert result["post_id"] == 22
    assert result["status"] == "publish"
    create_index = next(i for i, call in enumerate(calls) if call[0] == "POST" and call[1].endswith("/posts"))
    verify_index = next(
        i
        for i, call in enumerate(calls)
        if call[0] == "GET" and urlparse(call[1]).path.endswith("/posts/22")
    )
    publish_index = next(i for i, call in enumerate(calls) if call[0] == "POST" and call[1].endswith("/posts/22"))
    assert create_index < verify_index < publish_index
    saved = json.loads((story / "pipeline.json").read_text(encoding="utf-8"))
    assert saved["wordpress"]["post_id"] == 22
    assert (story / "wordpress-publish.json").is_file()


def test_existing_slug_without_local_id_is_blocked(tmp_path: Path, wp) -> None:
    story = _story(tmp_path)

    def transport(method, url, headers, body, timeout, max_bytes):
        if urlparse(url).path.endswith("/posts"):
            return wp.HTTPResponse(200, {}, [{"id": 99, "slug": "ai-financing-explained"}])
        raise AssertionError("publishing continued after duplicate detection")

    client = wp.WordPressClient(wp.WordPressConfig("https://example.com", "editor", "secret"), transport=transport)
    with pytest.raises(wp.WordPressError, match="slug already exists"):
        client.publish(story, gate_runner=lambda _: {"passed": True})


def test_update_rolls_back_when_verification_fails(tmp_path: Path, wp) -> None:
    story = _story(tmp_path, post_id=22)
    snapshot = {"id": 22, "slug": "old-slug", "status": "publish", "content": {"raw": "old"}}
    rollback_payloads = []

    def transport(method, url, headers, body, timeout, max_bytes):
        path = urlparse(url).path
        payload = json.loads(body.decode()) if body and headers.get("Content-Type") == "application/json" else None
        if path.endswith("/posts/22") and method == "GET":
            if not (story / "wordpress-before.json").exists():
                return wp.HTTPResponse(200, {}, snapshot)
            return wp.HTTPResponse(200, {}, {"id": 22, "slug": "wrong", "status": "draft", "featured_media": 10})
        if path.endswith("/categories") and method == "GET":
            return wp.HTTPResponse(200, {}, [{"id": 3}])
        if path.endswith("/tags") and method == "GET":
            return wp.HTTPResponse(200, {}, [{"id": 4}])
        if path.endswith("/media"):
            return wp.HTTPResponse(201, {}, {"id": 10})
        if path.endswith("/media/10"):
            return wp.HTTPResponse(200, {}, {"id": 10})
        if path.endswith("/posts/22") and method == "POST":
            rollback_payloads.append(payload)
            return wp.HTTPResponse(200, {}, {"id": 22, **(payload or {})})
        raise AssertionError((method, url))

    client = wp.WordPressClient(wp.WordPressConfig("https://example.com", "editor", "secret"), transport=transport)
    with pytest.raises(wp.WordPressError, match="verification failed"):
        client.publish(story, gate_runner=lambda _: {"passed": True})
    assert rollback_payloads[-1]["slug"] == "old-slug"
    assert rollback_payloads[-1]["status"] == "publish"
