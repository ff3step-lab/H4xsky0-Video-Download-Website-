"""URL detection and extraction layer.

No login, no cookies. yt-dlp extracts public streams; when the platform blocks
the datacenter IP or requires a session, the optional EXTERNAL_API_BASE hosted
resolver is used as a fallback. Private / friends-only / age-restricted videos
fail with a friendly message instead of asking for credentials.
"""
import re

import requests
import yt_dlp
from yt_dlp.utils import DownloadError, ExtractorError

from . import config, database


class ParseError(Exception):
    """User-facing extraction failure."""


class UnsupportedPlatform(ParseError):
    pass


class NeedLoginError(ParseError):
    pass


_PLATFORM_PATTERNS = [
    ("youtube", re.compile(r"(youtube\.com|youtu\.be|youtube-nocookie\.com)", re.I)),
    ("tiktok", re.compile(r"(tiktok\.com|douyin\.com|vt\.tiktok\.com)", re.I)),
    ("instagram", re.compile(r"instagram\.com", re.I)),
    ("facebook", re.compile(r"(facebook\.com|fb\.watch|fb\.com|fbcdn\.net)", re.I)),
]


def detect_platform(url: str) -> str:
    for name, pattern in _PLATFORM_PATTERNS:
        if pattern.search(url):
            return name
    return "unknown"


def _dedupe(formats: list[dict], limit: int) -> list[dict]:
    picked, seen = [], set()
    for f in formats:
        key = (f.get("height"), f.get("ext"), f.get("acodec"), f.get("vcodec"))
        if key in seen:
            continue
        seen.add(key)
        picked.append(f)
        if len(picked) >= limit:
            break
    return picked


def _pick_formats(info: dict, limit: int = 3) -> list[dict]:
    formats = info.get("formats") or []

    # 1) Progressive streams (audio + video in one file) are the safe default:
    #    they play in-browser / save directly, no ffmpeg merge needed.
    progressive = [
        f for f in formats
        if f.get("url")
        and f.get("vcodec") not in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    progressive.sort(key=lambda f: f.get("height") or 0, reverse=True)
    picked = _dedupe(progressive, limit)
    if picked:
        return picked

    # 2) Video-only fallbacks (DASH on YouTube). Marked needs_merge in the UI;
    #    production can extend this with an ffmpeg merge job into TEMP_DIR.
    video_only = [
        f for f in formats
        if f.get("url") and f.get("vcodec") not in (None, "none")
    ]
    video_only.sort(key=lambda f: f.get("height") or 0, reverse=True)
    return _dedupe(video_only, limit)


def _classify_exception(exc: Exception) -> ParseError:
    msg = str(exc).lower()
    login_markers = (
        "sign in", "log in", "login", "private", "age-restricted",
        "confirm you", "not a bot", "members-only", "friends only",
        "age check", "login wall",
    )
    if any(marker in msg for marker in login_markers):
        return NeedLoginError(
            "Ei video public noy, athoba platform login / bot-check chaiche. "
            "Cookie chara private, age-restricted ebong friends-only content namano possible noy."
        )
    return ParseError(
        "Video extract kora jayni. Link ta public kina check korun, abar try korun. "
        "Datacenter IP block kore thakle PROXY_URL ba EXTERNAL_API_BASE set korun."
    )


def _parse_with_ytdlp(url: str) -> dict:
    try:
        with yt_dlp.YoutubeDL(config.YTDLP_OPTS) as ydl:
            info = ydl.extract_info(url, download=False)
    except (ExtractorError, DownloadError) as exc:
        raise _classify_exception(exc) from exc
    except Exception as exc:  # network / unexpected parser error
        raise ParseError("Network ba parser error. Koyek second por abar try korun.") from exc

    if info.get("entries"):  # playlist edge case: first public item only
        info = info["entries"][0]

    streams = []
    for fmt in _pick_formats(info):
        height = fmt.get("height")
        streams.append({
            "format_id": fmt.get("format_id"),
            "label": f"{height or fmt.get('quality', '?')}p · {fmt.get('ext', 'mp4')}",
            "ext": fmt.get("ext", "mp4"),
            "height": height,
            "direct_url": fmt["url"],
            "headers": fmt.get("http_headers") or {},
            "needs_merge": fmt.get("acodec") in (None, "none"),
        })

    if not streams:
        raise ParseError(
            "Ei link theke playable stream pawya jayni. Private, deleted ba unsupported hote pare."
        )

    return {
        "title": info.get("title") or "Untitled",
        "author": info.get("uploader") or info.get("channel") or info.get("author") or "",
        "thumbnail": info.get("thumbnail") or "",
        "duration": info.get("duration"),
        "streams": streams,
    }


def _parse_external(url: str) -> dict | None:
    """Hosted resolver fallback for platforms that block anonymous scraping."""
    if not config.EXTERNAL_API_BASE:
        return None
    try:
        resp = requests.get(
            f"{config.EXTERNAL_API_BASE.rstrip('/')}/parse",
            params={"url": url},
            timeout=20,
            proxies=config.REQUESTS_PROXIES,
        )
        data = resp.json()
        if isinstance(data, dict) and data.get("streams"):
            for s in data["streams"]:
                s.setdefault("headers", {})
                s.setdefault("needs_merge", False)
            return data
    except Exception:
        return None
    return None


def parse(url: str) -> dict:
    url = url.strip()
    platform = detect_platform(url)
    if platform not in config.SUPPORTED:
        raise UnsupportedPlatform(
            f"Shudhu {', '.join(config.SUPPORTED)} link support kora hoy. Ai link: {platform or 'unknown'}."
        )

    try:
        data = _parse_with_ytdlp(url)
    except ParseError:
        data = _parse_external(url)
        if data is None:
            raise

    data["platform"] = platform
    data["source_url"] = url

    rows = []
    for stream in data["streams"]:
        rid = database.insert_stream(
            source_url=url,
            platform=platform,
            title=data.get("title", ""),
            author=data.get("author", ""),
            thumbnail=data.get("thumbnail", ""),
            format_id=stream.get("format_id"),
            direct_url=stream["direct_url"],
            headers=stream.get("headers", {}),
            ext=stream.get("ext", "mp4"),
            height=stream.get("height"),
            label=stream.get("label", "video"),
            ttl_seconds=config.RETENTION_SECONDS,
        )
        rows.append({
            "rid": rid,
            "label": stream.get("label", "video"),
            "ext": stream.get("ext", "mp4"),
            "height": stream.get("height"),
            "needs_merge": bool(stream.get("needs_merge")),
            "url": f"/api/download/{rid}",
        })

    return {
        "platform": platform,
        "title": data.get("title", ""),
        "author": data.get("author", ""),
        "thumbnail": data.get("thumbnail", ""),
        "duration": data.get("duration"),
        "streams": rows,
        "expires_in": config.RETENTION_SECONDS,
    }
