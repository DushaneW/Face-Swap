from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from faceswap.models import REQUIRED
from faceswap.pipeline.live import LiveSession
from faceswap.server.context import COOKIE, AppContext

router = APIRouter()
# single fixed thread, hopping between pool threads cost ~15 ms/frame
_LIVE_THREAD = ThreadPoolExecutor(max_workers=1, thread_name_prefix="faceswap-live")


@router.websocket("/api/live")
async def live(ws: WebSocket) -> None:
    await ws.accept()
    c: AppContext = ws.app.state.ctx
    s = c.sessions.get(ws.cookies.get(COOKIE))
    live_session = LiveSession(c.engine)
    latest: dict = {"item": None, "seq": 0, "closed": False}
    ready = asyncio.Event()

    async def reader() -> None:
        try:
            while True:
                msg = await ws.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                if msg.get("text"):
                    data = json.loads(msg["text"])
                    if isinstance(data.get("settings"), dict):
                        try:
                            live_session.update_settings(data["settings"])
                        except (ValueError, TypeError):
                            await ws.send_json({"error": "bad_settings"})
                elif msg.get("bytes"):
                    latest["seq"] += 1
                    latest["item"] = (msg["bytes"], latest["seq"])  # drop anything not processed yet
                    ready.set()
        finally:
            latest["closed"] = True
            ready.set()

    async def worker() -> None:
        loop = asyncio.get_running_loop()
        while True:
            await ready.wait()
            ready.clear()
            if latest["closed"]:
                return
            item, latest["item"] = latest["item"], None
            if item is None:
                continue
            if s is None or not s.consent:
                await ws.send_json({"error": "consent"})
                continue
            if s.identity is None:
                await ws.send_json({"error": "no_source"})
                continue
            if c.engine.store.missing(REQUIRED):
                await ws.send_json({"error": "models_missing"})
                continue
            raw, seq = item
            result = await loop.run_in_executor(_LIVE_THREAD, live_session.process, raw, s.identity)
            if result is None:
                continue
            await ws.send_json({"seq": seq, "faces": result.faces, "ms": round(result.ms, 1)})
            await ws.send_bytes(result.jpeg)

    tasks = [asyncio.create_task(reader()), asyncio.create_task(worker())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        for task in tasks:
            task.cancel()
