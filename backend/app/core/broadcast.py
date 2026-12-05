import asyncio, json
from datetime import datetime, timezone
class Broadcaster:
    def __init__(self):
        self.connections = {}  # workspace_id -> set[WebSocket]
        self.loop = None
    def register_loop(self, loop): self.loop = loop
    async def connect(self, ws, wid):
        await ws.accept(); self.connections.setdefault(str(wid), set()).add(ws)
    def disconnect(self, ws, wid):
        s = self.connections.get(str(wid))
        if s: s.discard(ws)
    def publish(self, wid, type_, payload):
        msg = json.dumps({"type": type_, "workspace_id": str(wid), "payload": payload, "ts": datetime.now(timezone.utc).isoformat().replace("+00:00","Z")})
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self._send(str(wid), msg), self.loop)
    async def _send(self, wid, msg):
        for ws in list(self.connections.get(wid, set())):
            try: await ws.send_text(msg)
            except Exception: self.connections[wid].discard(ws)
broadcaster = Broadcaster()
