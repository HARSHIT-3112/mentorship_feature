import asyncio
import json
from typing import Dict, Set
from fastapi import WebSocket
import redis.asyncio as redis


class WebSocketManager:
    def __init__(self, redis_url: str | None = None):
        self.active: Dict[str, Set[WebSocket]] = {}  # room_id -> set of websockets
        self.redis_url = redis_url
        self._redis = None
        self._sub_tasks = {}

    async def connect_redis(self):
        if self.redis_url and self._redis is None:
            self._redis = await aioredis.from_url(self.redis_url, encoding="utf-8", decode_responses=True)

    async def add(self, room_id: str, websocket: WebSocket):
        await websocket.accept()
        if room_id not in self.active:
            self.active[room_id] = set()
            # start redis listener for this room
            if self.redis_url:
                await self.connect_redis()
                task = asyncio.create_task(self._redis_listener(room_id))
                self._sub_tasks[room_id] = task
        self.active[room_id].add(websocket)

    async def remove(self, room_id: str, websocket: WebSocket):
        if room_id in self.active:
            self.active[room_id].discard(websocket)
            if not self.active[room_id]:
                # cancel redis listener
                task = self._sub_tasks.pop(room_id, None)
                if task:
                    task.cancel()
                self.active.pop(room_id, None)

    async def send_personal(self, websocket: WebSocket, message: dict):
        await websocket.send_text(json.dumps(message))

    async def broadcast(self, room_id: str, message: dict):
        # send to local process connections
        conns = list(self.active.get(room_id, []))
        data = json.dumps(message)
        for ws in conns:
            try:
                await ws.send_text(data)
            except Exception:
                # ignore broken sockets; cleanup will happen elsewhere
                pass
        # publish to redis for other processes
        if self._redis:
            await self._redis.publish(f"room:{room_id}", data)

    async def _redis_listener(self, room_id: str):
        # subscribe to room channel and broadcast messages received to local clients
        sub = self._redis.pubsub()
        await sub.subscribe(f"room:{room_id}")
        try:
            async for message in sub.listen():
                if message is None:
                    continue
                if message.get("type") == "message":
                    data = message.get("data")
                    # broadcast to local clients
                    await self._broadcast_raw(room_id, data)
        finally:
            await sub.unsubscribe(f"room:{room_id}")

    async def _broadcast_raw(self, room_id: str, raw: str):
        conns = list(self.active.get(room_id, []))
        for ws in conns:
            try:
                await ws.send_text(raw)
            except Exception:
                pass

# singleton instance (import this from routers)
ws_manager: WebSocketManager | None = None


async def get_ws_manager(redis_url=None):
    global ws_manager
    if ws_manager is None:
        ws_manager = WebSocketManager(redis_url=redis_url)
    await ws_manager.connect_redis()
    return ws_manager