"""Central configuration. Everything tunable through environment variables.

Design rules (kept on purpose):
* No cookies / no login session anywhere. Only public content.
* Downloads are proxied as a stream and never written to disk.
* Any temp file (e.g. future ffmpeg merge) lives RETENTION_SECONDS, then auto-deletes.
"""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Transient folders
TEMP_DIR = os.path.join(BASE_DIR, "temp_media")
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "downloads.db")

# Resolved download links / temp files live this many seconds. Default = 5 minutes.
RETENTION_SECONDS = int(os.getenv("RETENTION_SECONDS", "300"))

# Optional outbound proxy. Datacenter IPs (Render/VPS) are often bot-checked by
# YouTube / Meta / TikTok, so a residential/mobile proxy dramatically improves yield.
PROXY_URL = os.getenv("PROXY_URL", "").strip()

# Optional hosted resolver fallback. Contract:
#   GET {EXTERNAL_API_BASE}/parse?url=<video-url>
#   -> JSON {title, author, thumbnail, duration,
#            streams: [{label, ext, height, direct_url, headers, needs_merge}]}
# Use this when yt-dlp alone is blocked for Instagram/Facebook in production.
EXTERNAL_API_BASE = os.getenv("EXTERNAL_API_BASE", "").strip()

# yt-dlp runs WITHOUT cookies by design.
YTDLP_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "skip_download": True,
    "noplaylist": True,
    "extract_flat": False,
    "http_headers": {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    },
}
if PROXY_URL:
    YTDLP_OPTS["proxy"] = PROXY_URL

REQUESTS_PROXIES = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None

SUPPORTED = ("youtube", "tiktok", "instagram", "facebook")
