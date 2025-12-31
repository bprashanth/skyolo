from __future__ import annotations

import asyncio
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import get_env, load_config
from .auth import SessionStore, require_auth, set_session_cookie
from .rss_cache import load_feed, load_paper, refresh_feed
from .openai_realtime import create_realtime_call_sdp_answer
from .openai_summary import summarize_paper


app = FastAPI()
cfg = load_config()

APP_PASSWORD = get_env("APP_PASSWORD")
OPENAI_API_KEY = get_env("OPENAI_API_KEY")

sessions = SessionStore(ttl_seconds=24 * 3600)

# With Caddy reverse proxy same-origin, CORS is mostly irrelevant.
# Keep permissive for local debugging.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginReq(BaseModel):
    password: str

@app.post("/api/debug/sdp")
async def debug_sdp(request: Request) -> dict:
    require_auth(request, sessions)
    body = (await request.body()).decode("utf-8", errors="ignore")
    return {
        "len": len(body),
        "head": body[:120],
        "tail": body[-120:],
    }



@app.post("/api/login")
async def login(req: LoginReq, response: Response) -> dict:
    if req.password != APP_PASSWORD:
        raise HTTPException(status_code=401, detail="Wrong password")
    token = sessions.create()
    set_session_cookie(response, token)
    return {"ok": True}


@app.post("/api/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie("skyolo_session", path="/")
    return {"ok": True}


@app.get("/api/me")
async def me(request: Request) -> dict:
    require_auth(request, sessions)
    return {"ok": True}


@app.get("/api/feed")
async def get_feed(request: Request) -> dict:
    require_auth(request, sessions)
    return {"items": [i.__dict__ for i in load_feed(cfg.storage_root_dir)]}


@app.get("/api/paper/{paper_id}")
async def get_paper(request: Request, paper_id: str) -> dict:
    require_auth(request, sessions)
    p = load_paper(cfg.storage_root_dir, paper_id)
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    # do not return fulltext by default (can be large)
    return {
        "id": p["id"],
        "title": p["title"],
        "url": p["url"],
        "access": p["access"],
        "abstract": p.get("abstract", ""),
    }


@app.get("/api/paper/{paper_id}/content")
async def get_paper_content(request: Request, paper_id: str) -> dict:
    require_auth(request, sessions)
    p = load_paper(cfg.storage_root_dir, paper_id)
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    return {
        "id": p["id"],
        "title": p["title"],
        "url": p["url"],
        "access": p["access"],
        "abstract": p.get("abstract", ""),
        "fulltext": p.get("fulltext"),
    }


@app.post("/api/paper/{paper_id}/summary")
async def post_summary(request: Request, paper_id: str) -> dict:
    require_auth(request, sessions)
    p = load_paper(cfg.storage_root_dir, paper_id)
    if not p:
        raise HTTPException(status_code=404, detail="Not found")

    content = p.get("fulltext") or p.get("abstract") or ""
    if not content.strip():
        raise HTTPException(status_code=400, detail="No content available to summarize")

    # clip input
    max_chars = int(cfg.summary.get("max_input_chars", 120000))
    content = content[:max_chars]

    text = summarize_paper(
        api_key=OPENAI_API_KEY,
        model=cfg.summary["model"],
        prompt=cfg.summary["prompt"],
        title=p["title"],
        url=p["url"],
        content=content,
    )
    return {"summary": text}


@app.post("/api/realtime/call")
async def realtime_call(request: Request) -> Response:
    # Browser sends SDP offer as text/plain or application/sdp
    require_auth(request, sessions)
    offer = await request.body()
    sdp_offer = offer.decode("utf-8", errors="ignore").strip()
    if not sdp_offer:
        raise HTTPException(status_code=400, detail="Missing SDP offer")
    if len(sdp_offer.strip()) < 200:
        raise HTTPException(status_code=400, detail="SDP offer too short")

    # session config: set model + voice + system prompt.
    session_config = {
        "model": cfg.realtime["model"],
        "audio": {"output": {"voice": cfg.realtime["voice"]}},
        "instructions": cfg.realtime["system_prompt"],
    }


    sdp_answer = await create_realtime_call_sdp_answer(
        api_key=OPENAI_API_KEY,
        sdp_offer=sdp_offer,
        session_config=session_config,
    )

    return Response(content=sdp_answer, media_type="application/sdp")


async def _refresh_loop() -> None:
    # initial refresh quickly
    while True:
        try:
            await refresh_feed(
                feed_url=cfg.feed_url,
                root_dir=cfg.storage_root_dir,
                min_fulltext_chars=cfg.min_fulltext_chars,
                min_abstract_chars=cfg.min_abstract_chars,
            )
        except Exception:
            # swallow errors; next cycle will try again
            pass

        await asyncio.sleep(cfg.refresh_hours * 3600)


@app.on_event("startup")
async def startup() -> None:
    asyncio.create_task(_refresh_loop())

