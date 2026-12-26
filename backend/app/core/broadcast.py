import asyncio
import json
from datetime import UTC, datetime


class Broadcaster:
    def __init__(self):
        self.connections = {}  # workspace_id -> set[WebSocket]
        self.loop = None
    def register_loop(self, loop): self.loop = loop
    async def connect(self, ws, wid):
        # socket already accepted by ws_endpoint (first-message auth)
        conns = self.connections.setdefault(str(wid), set())
        if len(conns) >= 100:  # bound sockets per workspace
            await ws.close(code=1013); return False
        conns.add(ws); return True
    def disconnect(self, ws, wid):
        s = self.connections.get(str(wid))
        if s:
            s.discard(ws)
            if not s: del self.connections[str(wid)]  # don't leak empty sets
    def publish(self, wid, type_, payload):
        msg = json.dumps({"type": type_, "workspace_id": str(wid), "payload": payload, "ts": datetime.now(UTC).isoformat().replace("+00:00","Z")})
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self._send(str(wid), msg), self.loop)
    async def _send(self, wid, msg):
        # Concurrent with a per-socket timeout: one slow/dead client must not
        # head-of-line block delivery to the rest of the workspace.
        async def _one(ws):
            try: await asyncio.wait_for(ws.send_text(msg), timeout=5)
            except Exception:  # noqa: BLE001 - a dead socket must be dropped, not crash the broadcast
                self.disconnect(ws, wid)
        await asyncio.gather(*(_one(ws) for ws in list(self.connections.get(wid, set()))))
broadcaster = Broadcaster()
