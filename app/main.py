"""FastAPI entry point.

Flow:
1. POST /api/parse  -> detect platform, extract public stream metadata (no cookies),
                      store one DB row per quality with a RETENTION_SECONDS TTL.
2. GET  /api/download/{rid} -> stream the source CDN bytes through the server
                      (never written to disk); 410 when the TTL has expired.
3. Background scheduler purges expired rows and stale temp files every minute.
"""
import json
import os
import time
from contextlib import asynccontextmanager

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import cleanup, config, database, parsers


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    cleanup.start()
    yield
    cleanup.shutdown()


app = FastAPI(title="Cookie-less Multi Video Downloader", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ParseBody(BaseModel):
    url: str


@app.post("/api/parse")
def parse_video(body: ParseBody):
    url = (body.url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Valid URL din (https://...).")
    try:
        return parsers.parse(url)
    except parsers.UnsupportedPlatform as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except parsers.NeedLoginError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except parsers.ParseError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/download/{rid}")
def download_stream(rid: int):
    row = database.get_stream(rid)
    if not row:
        raise HTTPException(status_code=404, detail="Link pawya jayni. Notun kore URL paste korun.")

    if row["expires_at"] < time.time():
        raise HTTPException(
            status_code=410,
            detail="Link 5 minute por expire hoye geche. Notun kore URL paste korun.",
        )

    headers = json.loads(row["headers_json"] or "{}")
    try:
        resp = requests.get(
            row["direct_url"],
            headers=headers,
            stream=True,
            timeout=(10, 30),
            proxies=config.REQUESTS_PROXIES,
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Source server e connect kora jayni.") from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Source server returned {resp.status_code}.")

    safe_title = (row["title"] or "video").replace("/", "_").replace('"', "").strip()[:80] or "video"
    filename = f"{safe_title}.{row['ext'] or 'mp4'}"

    def iter_stream():
        try:
            for chunk in resp.iter_content(chunk_size=64 * 1024):
                if chunk:
                    yield chunk
        finally:
            resp.close()

    return StreamingResponse(
        iter_stream(),
        media_type="video/mp4",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/api/health")
def health():
    return {"ok": True, "retention_seconds": config.RETENTION_SECONDS, "proxy": bool(config.PROXY_URL)}


_STATIC_DIR = os.path.join(config.BASE_DIR, "static")
app.mount("/", StaticFiles(directory=_STATIC_DIR, html=True), name="static")
