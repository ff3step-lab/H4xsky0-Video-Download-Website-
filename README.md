# Cookie-less Multi Video Downloader (YouTube · TikTok · Instagram · Facebook)

FastAPI + vanilla JS demo project. **No login, no cookies, no account session.**
Server never stores video files — it parses public stream metadata and proxies bytes
as a stream. Resolved links expire after **5 minutes** (`RETENTION_SECONDS=300`),
and a background scheduler purges expired records / stale temp files every minute.

## Why this design

| Requirement | How it is handled |
|---|---|
| No cookie data anywhere | `yt-dlp` runs without `--cookies`; anonymous public extraction only |
| Server must not fill up with videos | Download endpoint **streams** bytes (`StreamingResponse`), never writes them |
| Auto-delete after ~5 minutes | DB rows carry `expires_at`; scheduler deletes expired rows + old `temp_media/` files |
| Works on Render free tier | Lightweight API + static frontend; heavy scraping can be offloaded to `EXTERNAL_API_BASE` / proxy |
| Private / restricted content | Rejected with a friendly 403 instead of asking for credentials |

## Project structure

```
video-downloader/
├── app/
│   ├── main.py        # FastAPI routes: /api/parse, /api/download/{rid}, /api/health
│   ├── config.py      # env vars, TTL, yt-dlp options, optional proxy / external API
│   ├── parsers.py     # platform detection, yt-dlp extraction, external fallback, error mapping
│   ├── database.py    # SQLite: one row per resolved quality with TTL
│   ├── cleanup.py     # APScheduler: purge expired rows + temp files every 60s
│   └── __init__.py
├── static/
│   ├── index.html     # paste-URL UI
│   ├── app.js         # parse request, render quality cards, expiry note
│   └── style.css
├── requirements.txt
├── render.yaml        # Render Blueprint
├── .env.example
└── README.md
```

## How a request flows

1. Browser POSTs the URL to `/api/parse`.
2. `parsers.detect_platform` identifies YouTube / TikTok / Instagram / Facebook.
3. `yt-dlp` extracts public formats (no cookies). Best progressive MP4 streams
   are kept; video-only DASH streams are flagged `needs_merge`.
4. Each quality is saved as a SQLite row with `expires_at = now + 300s`, and the
   UI receives `/api/download/<rid>` links.
5. On click, `/api/download/{rid}` checks the TTL, fetches the source CDN URL with
   the original headers, and streams the response to the browser (nothing on disk).
6. The scheduler deletes rows past TTL and any file older than TTL in `temp_media/`.

## Run locally

```bash
cd video-downloader
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
# open http://localhost:8000
```

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `RETENTION_SECONDS` | `300` | Link + temp-file TTL (5 minutes) |
| `PROXY_URL` | empty | Outbound proxy for blocked datacenter IPs |
| `EXTERNAL_API_BASE` | empty | Hosted parser fallback (IG/FB friendly); contract below |

External fallback contract:

```
GET {EXTERNAL_API_BASE}/parse?url=<video-url>
→ {
    "title": "...", "author": "...", "thumbnail": "...", "duration": 12,
    "streams": [{
      "label": "720p · mp4", "ext": "mp4", "height": 720,
      "direct_url": "https://...", "headers": {"User-Agent": "..."},
      "needs_merge": false
    }]
  }
```

## Deploy on Render

1. Push this folder to a GitHub repo.
2. Render Dashboard → **New Web Service** → pick the repo.
3. Blueprint `render.yaml` auto-fills: build `pip install -r requirements.txt`,
   start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`.
4. Optionally set `PROXY_URL` and `EXTERNAL_API_BASE` in the Environment tab.

Render notes:

- The free filesystem is **ephemeral** (wiped on restart/deploy) — another reason
  this app does not store media.
- Free instances sleep after inactivity; first request after sleep takes ~30s.
- Datacenter IPs are frequently bot-checked by YouTube/Meta/TikTok. If parsing
  fails often, add `PROXY_URL` (residential/mobile) or route IG/FB through
  `EXTERNAL_API_BASE`.

## Platform matrix (cookie-less reality)

| Platform | Anonymous extraction | Common failure |
|---|---|---|
| YouTube | Most public videos; progressive MP4 OK | Age-restricted / members-only; high-res DASH needs merge; bot-check on DC IPs |
| TikTok | Best anonymous support; watermark-less public links | Web links sometimes need `tt_chain_token`; CDN URLs expire ~24h |
| Instagram | Public Reels/posts only with proxy | Private accounts impossible; aggressive DC-IP blocking |
| Facebook | Public Watch/Reels occasionally parseable | Friends-only/private impossible; login walls on server IPs |

## Legal & Terms (read before launch)

- Download only content you **own** or have explicit permission to use.
- YouTube, Meta and TikTok Terms of Service restrict scraping/redistribution;
  this project is a technical demo for public/own content, not a redistribution service.
- The UI already shows this disclaimer; keep it visible.
- Do not add cookie/session-login features to bypass private/content walls — that
  increases legal risk and platform bans.

## Troubleshooting

- **Clicking a quality downloads a `.json` file (e.g. `1.json`)**: the download
  endpoint returned an error body (403 platform block, 410 expired link, 502
  upstream failure). The frontend now reads the error and shows it in the status
  bar instead of saving JSON. On Render datacenter IPs, set `PROXY_URL` or route
  the platform through `EXTERNAL_API_BASE`.
- **“Source returned non-video response”**: TikTok/Meta/YouTube blocked the server
  IP or the signed CDN URL expired; re-parse the URL (fresh signed URL) and use a
  residential/mobile proxy.
- **Duplicate quality rows**: formats are deduplicated by `(height, ext, codecs)`.

## Possible extensions

- **ffmpeg merge job**: for YouTube video-only formats, download to `temp_media/`,
  merge audio+video, serve, let the 5-minute scheduler delete the file.
- **Rate limiting**: add slowapi (`Limiter` + `MemoryStorage`) on `/api/parse`.
- **Cache**: short TTL (e.g. 60s) cache of parsed metadata per normalized URL.
- **Queue**: for many concurrent requests, move extraction to RQ/Celery workers.
