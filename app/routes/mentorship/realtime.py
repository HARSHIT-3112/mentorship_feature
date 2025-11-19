import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, status
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt, JWTError
from typing import Optional
import os
from app.db.database import SessionLocal  # your db session factory (sync)
from app.db.models.models_realtime import ChatMessage, Notification
from sqlalchemy.orm import Session
import asyncio

from app.realtime.ws_manager import get_ws_manager


router = APIRouter()


REDIS_URL = os.getenv("REDIS_URL")
JWT_SECRET = os.getenv("JWT_SECRET", "changeme")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


async def get_manager():
    return await get_ws_manager(redis_url=REDIS_URL)


# Basic token verification for WS - frontend should pass ?token=<jwt>
async def get_current_user_from_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload  # include user id, email, role etc
    except JWTError:
        return None


# Utility: run DB function in threadpool
async def run_db(fn, *args, **kwargs):
    return await asyncio.to_thread(fn, *args, **kwargs)


# Save chat message helper (sync DB example)
def save_chat_message(db: Session, room_id: str, sender_id: str, receiver_id: Optional[str], content: str):
    m = ChatMessage(room_id=room_id, sender_id=sender_id, receiver_id=receiver_id, content=content)
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


# Save notification helper
def create_notification(db: Session, user_id: str, actor_id: Optional[str], type_: str, payload: str):
    n = Notification(user_id=user_id, actor_id=actor_id, type=type_, payload=payload)
    db.add(n)
    db.commit()
    db.refresh(n)
    return n


@router.websocket("/ws/chat/{room_id}")
async def ws_chat(room_id: str, websocket: WebSocket, token: Optional[str] = None, manager=Depends(get_manager)):
    # token is passed as query param: ws://.../ws/chat/booking:123?token=ey...
    if token is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user = await get_current_user_from_token(token)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user_id = user.get("sub") or user.get("user_id")

    await manager.add(room_id, websocket)

    try:
        while True:
            data = await websocket.receive_text()
            # parse expected message structure
            # {"type":"chat.message","content":"hello","receiver_id": "..."}
            try:
                payload = json.loads(data)
            except Exception:
                continue
            if payload.get("type") == "chat.message":
                content = payload.get("content")
                receiver_id = payload.get("receiver_id")
                # persist message in DB (sync) via thread
                def _save():
                    db = SessionLocal()
                    try:
                        msg = save_chat_message(db, room_id, user_id, receiver_id, content)
                        # create notification for receiver
                        if receiver_id:
                            create_notification(db, receiver_id, user_id, "chat_message", json.dumps({"room_id": room_id, "message_id": msg.id}))
                        return {"id": msg.id, "sender_id": msg.sender_id, "content": msg.content, "sent_at": str(msg.sent_at)}
                    finally:
                        db.close()
                saved = await run_db(_save)

                # broadcast to room
                await manager.broadcast(room_id, {"event": "chat.message", "data": saved})

            elif payload.get("type") == "typing":
                await manager.broadcast(room_id, {"event": "typing", "data": {"user_id": user_id}})

    except WebSocketDisconnect:
        await manager.remove(room_id, websocket)


@router.websocket("/ws/booking/mentor/{mentor_id}")
async def ws_booking_mentor(mentor_id: str, websocket: WebSocket, token: Optional[str] = None, manager=Depends(get_manager)):
    # mentors connect to this to receive booking updates for their mentor id
    if token is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user = await get_current_user_from_token(token)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user_id = user.get("sub") or user.get("user_id")
    # Optional: verify that connecting user is allowed for this mentor_id (omitted)
    room_id = f"mentor:{mentor_id}"
    await manager.add(room_id, websocket)

    try:
        while True:
            # keep connection alive; you may allow clients to send pings or commands
            await asyncio.sleep(60)
    except WebSocketDisconnect:
        await manager.remove(room_id, websocket)