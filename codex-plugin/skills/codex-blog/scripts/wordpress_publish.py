#!/usr/bin/env python3
"""Publish a gated Codex Blog story through the WordPress REST API."""

from __future__ import annotations

import argparse
import base64
import html
from html.parser import HTMLParser
import importlib.util
import json
import os
import re
import stat
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable


SCRIPT_DIR = Path(__file__).resolve().parent


def _load_sibling(module_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPT_DIR / filename)
    if not spec or not spec.loader:
        raise RuntimeError(f"unable to load {filename}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hero = _load_sibling("codex_blog_wordpress_hero", "hero.py")
quality_gate = _load_sibling("codex_blog_wordpress_quality_gate", "quality_gate.py")


HTTP_TIMEOUT = 20
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_LOCAL_JSON_BYTES = 1024 * 1024
MAX_ARTICLE_BYTES = 10 * 1024 * 1024
ALLOWED_TAGS = {
    "p", "br", "h1", "h2", "h3", "h4", "strong", "em", "blockquote",
    "ul", "ol", "li", "a", "code", "pre", "figure", "figcaption", "table",
    "thead", "tbody", "tr", "th", "td", "hr",
}
VOID_TAGS = {"br", "hr"}
ALLOWED_ATTRS = {"a": {"href", "title", "rel"}, "th": {"scope"}, "td": {"colspan", "rowspan"}}
Transport = Callable[[str, str, dict[str, str], bytes | None, int, int], "HTTPResponse"]


class WordPressError(RuntimeError):
    """Raised when configuration, publishing, or verification fails."""


class HTTPResponse:
    """Small transport-neutral HTTP response container."""

    def __init__(self, status: int, headers: dict[str, str], data: Any):
        self.status = status
        self.headers = headers
        self.data = data


class WordPressConfig:
    """Validated WordPress connection settings."""

    def __init__(self, base_url: str, username: str, app_password: str):
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme != "https":
            raise WordPressError("WordPress base URL must use HTTPS")
        if not parsed.hostname or parsed.username or parsed.password:
            raise WordPressError("WordPress base URL must contain a valid host and no credentials")
        if parsed.query or parsed.fragment:
            raise WordPressError("WordPress base URL must not contain a query or fragment")
        if not username or not app_password:
            raise WordPressError("WordPress username and application password are required")
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.app_password = app_password
        self.host = parsed.hostname.lower()

    @classmethod
    def from_env(cls) -> "WordPressConfig":
        return cls(
            os.environ.get("TONINO_WP_BASE_URL", ""),
            os.environ.get("TONINO_WP_USERNAME", ""),
            os.environ.get("TONINO_WP_APP_PASSWORD", ""),
        )


def redact_secrets(message: str, config: WordPressConfig | None = None) -> str:
    """Remove configured credentials from a user-facing diagnostic."""
    values = []
    if config is not None:
        values.extend((config.username, config.app_password))
    values.extend(
        value
        for value in (
            os.environ.get("TONINO_WP_USERNAME"),
            os.environ.get("TONINO_WP_APP_PASSWORD"),
        )
        if value
    )
    redacted = message
    for value in sorted({value for value in values if value}, key=len, reverse=True):
        redacted = redacted.replace(value, "[redacted]")
    return redacted


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        raise WordPressError(f"HTTP redirect refused ({code})")


def _default_transport(
    method: str,
    url: str,
    headers: dict[str, str],
    body: bytes | None,
    timeout: int,
    max_bytes: int,
) -> HTTPResponse:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise WordPressError("WordPress response exceeds size limit")
            content_type = response.headers.get("Content-Type", "")
            if "application/json" not in content_type.lower():
                raise WordPressError("WordPress returned a non-JSON response")
            return HTTPResponse(response.status, dict(response.headers), json.loads(raw.decode("utf-8")))
    except WordPressError:
        raise
    except urllib.error.HTTPError as exc:
        raw = exc.read(min(max_bytes, 65536))
        detail = raw.decode("utf-8", errors="replace")[:500]
        raise WordPressError(f"WordPress HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise WordPressError(f"WordPress request failed: {exc}") from exc


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.suppressed = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "iframe", "object", "embed"}:
            self.suppressed += 1
            return
        if self.suppressed or tag not in ALLOWED_TAGS:
            return
        safe_attrs: list[str] = []
        for name, value in attrs:
            name = name.lower()
            if name.startswith("on") or name not in ALLOWED_ATTRS.get(tag, set()) or value is None:
                continue
            if name == "href":
                parsed = urllib.parse.urlparse(html.unescape(value).strip())
                if parsed.scheme and parsed.scheme.lower() not in {"https", "http", "mailto"}:
                    continue
            safe_attrs.append(f' {name}="{html.escape(value, quote=True)}"')
        self.parts.append(f"<{tag}{''.join(safe_attrs)}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "iframe", "object", "embed"}:
            self.suppressed = max(0, self.suppressed - 1)
            return
        if not self.suppressed and tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self.suppressed:
            self.parts.append(html.escape(data))

    def handle_entityref(self, name: str) -> None:
        if not self.suppressed:
            self.parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if not self.suppressed:
            self.parts.append(f"&#{name};")


def markdown_to_safe_html(markdown_text: str) -> str:
    """Convert Markdown then allowlist the resulting HTML."""
    try:
        import markdown  # type: ignore

        rendered = markdown.markdown(markdown_text, extensions=("tables", "fenced_code"))
    except ImportError:
        blocks = [block.strip() for block in markdown_text.split("\n\n") if block.strip()]
        rendered_parts = []
        for block in blocks:
            heading = re.match(r"^(#{1,4})\s+(.+)$", block)
            if heading:
                level = len(heading.group(1))
                rendered_parts.append(f"<h{level}>{html.escape(heading.group(2))}</h{level}>")
            else:
                rendered_parts.append(f"<p>{html.escape(block)}</p>")
        rendered = "\n".join(rendered_parts)
    sanitizer = _Sanitizer()
    sanitizer.feed(rendered)
    sanitizer.close()
    return "".join(sanitizer.parts)


def _atomic_json(path: Path, value: Any) -> None:
    if path.exists() and path.is_symlink():
        raise WordPressError(f"refusing symlink output: {path}")
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read_local_text(path: Path, *, max_bytes: int) -> str:
    """Read a bounded regular UTF-8 file without following a symlink."""
    if path.is_symlink():
        raise WordPressError(f"local file must not be a symlink: {path.name}")
    try:
        info = path.stat()
    except OSError as exc:
        raise WordPressError(f"unable to read local file {path.name}: {exc}") from exc
    if not stat.S_ISREG(info.st_mode):
        raise WordPressError(f"local file must be regular: {path.name}")
    if info.st_size > max_bytes:
        raise WordPressError(f"local file exceeds size limit: {path.name}")
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise WordPressError(f"unable to read local file {path.name}: {exc}") from exc


def _json_file(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(read_local_text(path, max_bytes=MAX_LOCAL_JSON_BYTES))
    except (WordPressError, json.JSONDecodeError) as exc:
        raise WordPressError(f"invalid {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise WordPressError(f"{path.name} must contain an object")
    return value


class WordPressClient:
    """Minimal WordPress posts, terms, media, and AIOSEO client."""

    def __init__(self, config: WordPressConfig, *, transport: Transport = _default_transport):
        self.config = config
        self.transport = transport

    def _url(self, endpoint: str, query: dict[str, Any] | None = None) -> str:
        endpoint = endpoint.lstrip("/")
        url = f"{self.config.base_url}/wp-json/wp/v2/{endpoint}"
        if query:
            url += "?" + urllib.parse.urlencode(query, doseq=True)
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != self.config.host:
            raise WordPressError("request escaped the configured HTTPS WordPress host")
        return url

    def _request(
        self,
        method: str,
        endpoint: str,
        *,
        payload: dict[str, Any] | None = None,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
        query: dict[str, Any] | None = None,
    ) -> Any:
        token = base64.b64encode(
            f"{self.config.username}:{self.config.app_password}".encode("utf-8")
        ).decode("ascii")
        request_headers = {"Authorization": f"Basic {token}", "Accept": "application/json"}
        request_headers.update(headers or {})
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        response = self.transport(
            method,
            self._url(endpoint, query),
            request_headers,
            body,
            HTTP_TIMEOUT,
            MAX_RESPONSE_BYTES,
        )
        if not 200 <= response.status < 300:
            raise WordPressError(f"WordPress HTTP {response.status}")
        return response.data

    def doctor(self) -> dict[str, Any]:
        user = self._request("GET", "users/me", query={"context": "edit"})
        return {"ok": True, "user_id": user.get("id"), "name": user.get("name")}

    def _resolve_terms(self, taxonomy: str, names: list[str]) -> list[int]:
        ids: list[int] = []
        for name in names:
            matches = self._request("GET", taxonomy, query={"search": name, "per_page": 100})
            exact = next(
                (item for item in matches if str(item.get("name", "")).casefold() == name.casefold()),
                matches[0] if matches else None,
            )
            if exact:
                ids.append(int(exact["id"]))
            else:
                created = self._request("POST", taxonomy, payload={"name": name})
                ids.append(int(created["id"]))
        return ids

    def _upload_hero(self, story: Path) -> int:
        validation = hero.validate_hero(story)
        if not validation["valid"]:
            raise WordPressError("invalid hero: " + "; ".join(validation["errors"]))
        metadata = validation["metadata"]
        image_path = story / metadata["file"]
        uploaded = self._request(
            "POST",
            "media",
            body=image_path.read_bytes(),
            headers={
                "Content-Type": metadata["mime_type"],
                "Content-Disposition": f'attachment; filename="{image_path.name}"',
            },
        )
        media_id = int(uploaded["id"])
        self._request(
            "POST",
            f"media/{media_id}",
            payload={
                "alt_text": metadata["alt_text"],
                "caption": metadata["caption"],
                "description": metadata["description"],
            },
        )
        return media_id

    def _verify_post(self, post_id: int, *, slug: str, status: str, media_id: int) -> dict[str, Any]:
        remote = self._request("GET", f"posts/{post_id}", query={"context": "edit"})
        failures = []
        if remote.get("slug") != slug:
            failures.append("slug")
        if remote.get("status") != status:
            failures.append("status")
        if int(remote.get("featured_media") or 0) != media_id:
            failures.append("featured_media")
        if failures:
            raise WordPressError("verification failed: " + ", ".join(failures))
        return remote

    def _rollback_snapshot(self, post_id: int, snapshot: dict[str, Any]) -> None:
        payload: dict[str, Any] = {}
        for field in ("slug", "status", "title", "content", "excerpt", "featured_media", "categories", "tags"):
            if field not in snapshot:
                continue
            value = snapshot[field]
            if isinstance(value, dict) and "raw" in value:
                value = value["raw"]
            payload[field] = value
        self._request("POST", f"posts/{post_id}", payload=payload)

    def publish(
        self,
        story_dir: str | Path,
        *,
        force_draft: bool = False,
        gate_runner: Callable[[Path], dict[str, Any]] = quality_gate.run_gate,
    ) -> dict[str, Any]:
        """Create/update a complete draft, verify it, then optionally publish."""
        story = Path(story_dir)
        gate = gate_runner(story)
        if not gate.get("passed"):
            raise WordPressError("final quality gate has not passed")
        metadata = _json_file(story / "wordpress-payload.json")
        state = _json_file(story / "pipeline.json")
        wordpress_state = state.setdefault("wordpress", {})
        post_id = wordpress_state.get("post_id")
        snapshot: dict[str, Any] | None = None
        if post_id is None:
            duplicates = self._request("GET", "posts", query={"slug": metadata["slug"], "context": "edit"})
            if duplicates:
                raise WordPressError("slug already exists remotely without a local wp_post_id")
        else:
            post_id = int(post_id)
            snapshot = self._request("GET", f"posts/{post_id}", query={"context": "edit"})
            _atomic_json(story / "wordpress-before.json", snapshot)

        category_ids = self._resolve_terms("categories", list(metadata["categories"]))
        tag_ids = self._resolve_terms("tags", list(metadata["tags"]))
        media_id = self._upload_hero(story)
        content = markdown_to_safe_html(
            read_local_text(story / "article.md", max_bytes=MAX_ARTICLE_BYTES)
        )
        aioseo = {
            "title": metadata.get("seo_title") or metadata["title"],
            "description": metadata["meta_description"],
        }
        draft_payload = {
            "title": metadata["title"],
            "slug": metadata["slug"],
            "excerpt": metadata["excerpt"],
            "content": content,
            "status": "draft",
            "categories": category_ids,
            "tags": tag_ids,
            "featured_media": media_id,
            "aioseo_meta_data": aioseo,
        }
        warnings: list[str] = []
        try:
            remote = self._request(
                "POST", "posts" if post_id is None else f"posts/{post_id}", payload=draft_payload
            )
            post_id = int(remote["id"])
            verified_draft = self._verify_post(
                post_id, slug=metadata["slug"], status="draft", media_id=media_id
            )
            remote_aioseo = verified_draft.get("aioseo_meta_data")
            if isinstance(remote_aioseo, dict):
                if remote_aioseo.get("title") not in {None, aioseo["title"]}:
                    raise WordPressError("verification failed: AIOSEO title")
                if remote_aioseo.get("description") not in {None, aioseo["description"]}:
                    raise WordPressError("verification failed: AIOSEO description")
                if "keyphrases" in remote_aioseo:
                    aioseo["keyphrases"] = {
                        "focus": {"keyphrase": metadata["focus_keyphrase"]}
                    }
                    self._request(
                        "POST",
                        f"posts/{post_id}",
                        payload={"aioseo_meta_data": aioseo},
                    )
                else:
                    warnings.append(
                        "focus keyphrase retained locally; AIOSEO keyphrases field was not advertised"
                    )
            else:
                warnings.append(
                    "focus keyphrase retained locally; AIOSEO metadata was not returned for verification"
                )
            final_status = "draft"
            if not force_draft:
                self._request("POST", f"posts/{post_id}", payload={"status": "publish"})
                self._verify_post(post_id, slug=metadata["slug"], status="publish", media_id=media_id)
                final_status = "publish"
        except Exception as exc:
            if snapshot is not None and post_id is not None:
                try:
                    self._rollback_snapshot(int(post_id), snapshot)
                except Exception:
                    pass
            elif post_id is not None:
                try:
                    self._request("DELETE", f"posts/{post_id}", query={"force": True})
                except Exception:
                    pass
            if isinstance(exc, WordPressError):
                raise
            raise WordPressError(f"publishing failed: {exc}") from exc

        wordpress_state.update(
            {"post_id": post_id, "media_id": media_id, "remote_status": final_status}
        )
        _atomic_json(story / "pipeline.json", state)
        report = {"ok": True, "post_id": post_id, "media_id": media_id, "status": final_status, "warnings": warnings}
        _atomic_json(story / "wordpress-publish.json", report)
        return report

    def verify(self, story_dir: str | Path) -> dict[str, Any]:
        story = Path(story_dir)
        state = _json_file(story / "pipeline.json")
        metadata = _json_file(story / "wordpress-payload.json")
        wp_state = state.get("wordpress", {})
        if not wp_state.get("post_id") or not wp_state.get("media_id"):
            raise WordPressError("local WordPress identifiers are missing")
        remote = self._verify_post(
            int(wp_state["post_id"]),
            slug=metadata["slug"],
            status=wp_state.get("remote_status") or "draft",
            media_id=int(wp_state["media_id"]),
        )
        return {"ok": True, "post_id": remote["id"], "status": remote["status"]}

    def rollback(self, story_dir: str | Path) -> dict[str, Any]:
        story = Path(story_dir)
        state = _json_file(story / "pipeline.json")
        snapshot = _json_file(story / "wordpress-before.json")
        post_id = state.get("wordpress", {}).get("post_id")
        if not post_id:
            raise WordPressError("local WordPress post ID is missing")
        self._rollback_snapshot(int(post_id), snapshot)
        return {"ok": True, "post_id": int(post_id), "rolled_back": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    publish = commands.add_parser("publish")
    publish.add_argument("story_dir")
    publish.add_argument("--force-draft", action="store_true")
    for name in ("verify", "rollback"):
        command = commands.add_parser(name)
        command.add_argument("story_dir")
    args = parser.parse_args(argv)
    config: WordPressConfig | None = None
    try:
        config = WordPressConfig.from_env()
        client = WordPressClient(config)
        if args.command == "doctor":
            result = client.doctor()
        elif args.command == "publish":
            result = client.publish(args.story_dir, force_draft=args.force_draft)
        elif args.command == "verify":
            result = client.verify(args.story_dir)
        else:
            result = client.rollback(args.story_dir)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except WordPressError as exc:
        print(json.dumps({"ok": False, "error": redact_secrets(str(exc), config)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    sys.exit(main())
