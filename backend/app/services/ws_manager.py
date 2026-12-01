from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List

from fastapi import WebSocket


class MissionWebSocketManager:
    """Manages active WebSocket subscribers per mission ID."""

    def __init__(self):
        self._connections: Dict[int, List[WebSocket]] = defaultdict(list)

    async def connect(self, mission_id: int, websocket: WebSocket):
        await websocket.accept()
        self._connections[mission_id].append(websocket)

    def disconnect(self, mission_id: int, websocket: WebSocket):
        if websocket in self._connections[mission_id]:
            self._connections[mission_id].remove(websocket)

    async def broadcast(self, mission_id: int, event: dict):
        payload = {
            **event,
            "mission_id": mission_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        stale: List[WebSocket] = []
        for ws in list(self._connections.get(mission_id, [])):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(mission_id, ws)


ws_manager = MissionWebSocketManager()
