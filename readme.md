# Day 5 — Real-time Features & WebSocket Integration

**Purpose:** Document what was implemented on Day 5 (backend — Ashkan) and provide clear front-end integration instructions, message formats, endpoints, environment configuration, and usage examples so front-end engineers can connect to and use the real-time features.

**Files added / modified**

* `models_realtime.py` — new DB models: `Notification`, `ChatMessage` (with SQLAlchemy relationships)
* `realtime/ws_manager.py` — `WebSocketManager` singleton with Redis pub/sub support
* `routers/realtime.py` — FastAPI websocket endpoints:

  * `/ws/chat/{room_id}` — chat room websocket
  * `/ws/booking/mentor/{mentor_id}` — mentor booking updates websocket
* `utils/slot_lock.py` — Redis-based atomic slot locking helpers
* Alembic migration snippet (if you use Alembic) to create `notifications` and `chat_messages` tables

---

## Summary of implemented backend features

1. **Real-time booking updates & notifications**

   * When bookings are created/updated/cancelled the backend publishes events to Redis channels and local websocket clients.
   * Two channel patterns are used:

     * `mentor:{mentor_id}` — for mentor-focused updates (availability updates, new bookings, booking status changes)
     * `booking:{booking_id}` — for booking-specific updates (students watching a booking)
   * Events are also persisted as `Notification` rows for later retrieval.

2. **Live chat foundation**

   * Chat messages are sent via `/ws/chat/{room_id}`.
   * Messages persist in `chat_messages` table.
   * Notifications are created for receivers when messages arrive.
   * Supports message types: `chat.message`, `typing`.

3. **Real-time availability updates**

   * When mentor availability changes or slots become booked, the system publishes `availability.update` events to the mentor room.
   * Frontend can immediately update calendars and disable booked slots.

4. **WebSocket connections with Redis pub/sub**

   * `WebSocketManager` maintains in-memory connections per room and uses Redis `PUB/SUB` to propagate messages across multiple server instances.

5. **Slot locking**

   * `utils/slot_lock.py` implements atomic Redis locks to prevent double bookings across processes.
   * Lock key pattern: `slot:mentor:{mentor_id}:{slot_start_iso}` with configurable TTL.

---

## Environment & startup

Required environment variables (add to `.env` or deployment config):

```env
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=changeme
JWT_ALGORITHM=HS256
EXTERNAL_URL=https://your-frontend.example
```

Install dependencies (example):

```bash
pip install fastapi uvicorn aioredis sqlalchemy pydantic python-jose
```

Start services locally for testing:

* Redis: `redis-server`
* API: `uvicorn main:app --reload`

---

## WebSocket connection conventions

**Base WebSocket URL (example)**

```
wss://api.example.com
```

**Authentication**

* Frontend must include a valid JWT as a query parameter when opening the WebSocket connection.
* Example: `wss://api.example.com/ws/chat/booking:123?token=<JWT_TOKEN>`
* The backend decodes the token to identify the user. Replace the token verification snippet with your auth utils if you have a different JWT payload.

**Room naming conventions**

* Chat rooms:

  * `booking:{booking_id}` — room scoped to a booking (participants: mentor + student(s))
  * `user:{user_id}` — private user room (optional)
  * `custom:<some-id>` — any custom room (e.g., team-room-abc)

* Mentor notifications / availability:

  * `mentor:{mentor_id}` — all mentors' clients should subscribe to this room to receive booking/availability updates

* Booking-specific notification:

  * `booking:{booking_id}`

---

## Message formats (WebSocket payloads)

All messages exchanged over websockets are JSON strings.

### Chat messages (client -> server)

```json
{
  "type": "chat.message",
  "content": "Hello, I'm joining the session",
  "receiver_id": "user-xyz"  // optional
}
```

### Chat messages (server -> clients)

```json
{
  "event": "chat.message",
  "data": {
    "id": "msg-uuid",
    "sender_id": "user-abc",
    "content": "Hello, I'm joining the session",
    "sent_at": "2025-10-13T...Z"
  }
}
```

### Typing indicator (client -> server)

```json
{ "type": "typing" }
```

### Typing indicator (server -> clients)

```json
{ "event": "typing", "data": { "user_id": "user-abc" } }
```

### Booking update publish (server -> clients)

```json
{
  "event": "booking.update",
  "data": {
    "booking_id": "booking-uuid",
    "status": "confirmed",
    "slot_start": "2025-10-14T09:00:00+03:00",
    "slot_end": "2025-10-14T10:00:00+03:00"
  }
}
```

### Availability update publish (server -> clients)

```json
{
  "event": "availability.update",
  "data": { "slot_id": "slot-uuid","is_booked": true }
}
```

---

## HTTP endpoints recommended (not all implemented in Day5)

Add these endpoints on top of the WebSocket flows for persistence and initial data loading:

* `GET /api/chat/{room_id}/messages?limit=50&before=<message_id|timestamp>` — return last N messages for the room (pagination).
* `GET /api/notifications?limit=50&only_unread=true` — return user notifications.
* `POST /api/notifications/mark_read` — mark notifications as read.

**Why these matter:**

* On initial page load, the frontend should fetch message history using HTTP, then open a WebSocket to receive live messages. This avoids missing messages while the page is loading.

---

## Front-end integration guide

### 1) Basic connection flow (chat on booking page)

1. Fetch user JWT via normal auth flow (already used on page loads).
2. Fetch initial chat message history via HTTP endpoint: `GET /api/chat/booking:{booking_id}/messages?limit=50`.
3. Open WebSocket:

```js
const token = getJWT();
const room = `booking:${bookingId}`;
const ws = new WebSocket(`wss://api.example.com/ws/chat/${room}?token=${token}`);

ws.onopen = () => console.log('ws opened');
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  handleWsMessage(msg);
}

ws.onclose = () => {
  // Reconnect logic (see reconnect below)
}

// send a chat message
ws.send(JSON.stringify({type: 'chat.message', content: 'Hi!', receiver_id: mentorUserId}));
```

**Note:** Always fetch history first so you can display prior messages before receiving live ones.

### 2) Booking page (mentor notifications & calendar updates)

1. Open `wss://api.example.com/ws/booking/mentor/{mentor_id}?token={token}` on mentor's dashboard.
2. On receiving `booking.update` events, update the calendar UI and the booking list.
3. On `availability.update` events, mark affected slots as unavailable in the UI.

### 3) Handling reconnection and missed messages

* Implement an exponential backoff reconnect strategy on `onclose`. Example: try 1s, 2s, 4s, up to a max.
* On reconnect, re-fetch recent messages and notifications via HTTP so the client can reconcile anything missed while disconnected.
* For critical flows (e.g., booking confirmation), use the HTTP API to confirm final booking state; WS messages are best-effort for real-time UX.

### 4) Slot locking in the frontend

* Before showing a confirmation UI, request the backend to `acquire_slot_lock` for the selected slot via an HTTP endpoint that calls `acquire_slot_lock`:

  * `POST /api/bookings/lock` with payload `{ mentor_id, slot_start_iso }`.
  * If lock acquisition fails (returns 409), show a friendly message: "Slot just reserved by someone else — please choose another time."
  * On success, proceed to create a booking via `POST /api/bookings`.
  * After booking is created, the backend will `publish_booking_update` and the frontend should `release_slot_lock` (or let TTL expire).

**Important:** Keep lock TTL short (e.g., 30–60 seconds) and show a countdown UI so users know they must complete the booking quickly.

---

## Security considerations & best practices

1. **Authenticate WebSocket connections.** Do not accept anonymous connections to rooms that reveal private data. Validate that the connecting user is allowed to subscribe to the requested room (e.g., booking participants only).
2. **Authorization checks on server actions.** When messages are persisted or booking updates are published, verify that the acting user actually has permission to perform that action.
3. **Sanitize message content.** Apply length limits and sanitize or escape content before persisting or showing in the UI.
4. **Rate-limiting.** Implement server-side rate limiting and per-connection message throttling to prevent abuse.
5. **Message size.** Cap maximum message size to prevent DoS via giant frames.
6. **Use secure websockets in production** (`wss://`) and ensure TLS termination at your load balancer or API gateway.

---

## Operational notes

* **Horizontal scaling:** the `WebSocketManager` relies on Redis pub/sub to propagate messages across processes. Make sure all app instances point to the same Redis.
* **Persistence & retention:** implement message retention policies (e.g., keep messages for X days) and pagination for history endpoints.
* **Monitoring:** track WS connection counts, Redis pub/sub latency, and error rates.

---

## Next recommended tasks (frontend & backend)

* Implement the HTTP endpoints for message history and notification retrieval.
* Add permission checks in websocket connect handlers to ensure only allowed users connect to rooms.
* Add JSON schema validation for WS payloads (server-side) to reject malformed messages early.
* Implement a lightweight presence system (who is online in a room) if needed.
* Add unit & integration tests for slot locking, publish/subscribe, and websocket handlers.

---

## Troubleshooting

* **No messages received across instances:** ensure `REDIS_URL` is correct and reachable by all instances.
* **Messages not persisted:** check DB session handling in `save_chat_message` helpers. If using async DB sessions, adapt save functions accordingly.
* **Slot lock contention:** increase TTL slightly or show a clearer UX prompt; ensure the lock key uses deterministic ISO-format timezone-inclusive timestamps so all servers compute the same key.

---

If you want, I can also:

* Add the `GET /api/chat/{room_id}/messages` endpoint implementation (code + alembic migration for `chat_messages` indexes),
* Add robust JWT verification tied to your `User` model, and
* Provide a small React component that handles message history, WS connection, reconnection and shows typing indicators.

---

*End of Day 5*
# mentorship_feature
