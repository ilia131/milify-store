# Milify Backend Phase 1.1 — Collaborative Listening

## Plans and entitlement

| Plan | Price in toman | Days | Total seats | Guests |
|---|---:|---:|---:|---:|
| Duo Listening | 100,000 | 30 | 2 | 1 |
| Family Listening | 200,000 | 30 | 6 | 5 |

`subscriptions/0013_listening_plans` adds the optional capacity field and seeds both plans. `listening_rooms/0001_initial` creates the room, participant, queue and invitation tables. Apply with `python manage.py migrate` on the project's PostgreSQL instance with its existing extensions, including `pg_trgm`. Plans are returned by `GET /api/subscriptions/plans/`.

The host must own an active subscription within its start and expiry dates. A subscription and a host can each back only one open room. Users can occupy only one active room at a time. Expired rooms immediately stop accepting requests and a renewed host can replace an expired room. Joins lock the user and room, then check available seats. Invitations are addressed to one account, expire after at most 24 hours and are single use.

Queue entries reference `music.Songs` and store the contributor. Members can add songs and remove their own entries. The host can remove any entry and controls playback. Queue insertion and playback verify publication, the presence of an audio file and each member's access through the existing artist subscription rules. A new guest must also have access to the current track. Audio URLs are resolved per listener via the existing player serializer and are omitted from shared WebSocket messages.

## REST API

All paths in this table are relative to `/api/listening-rooms/`. Send `Authorization: Bearer <access-token>`. The existing JWT cookie flow retains its CSRF requirements for writes.

| Method | Path | Use |
|---|---|---|
| POST / GET | root | Create a room or list active memberships |
| GET | `{room}/` | Get room and playback state |
| GET | `invitations/` | List pending invitations for the caller |
| POST | `{room}/invitations/` | Host invites a user with `{"user":42}` |
| POST | `{room}/join/` | Invitee accepts with `{"invitation":"<uuid>"}` |
| POST | `{room}/leave/` | Guest leaves |
| POST | `{room}/close/` | Host closes the room |
| GET | `{room}/participants/` | List members |
| GET | `{room}/queue/` | Read the queue in insertion order |
| POST | `{room}/queue/add/` | Add a track with `{"song":"<Songs.unique_id>"}` |
| DELETE | `{room}/queue/{item}/` | Remove one queue entry |
| POST | `{room}/playback/` | Host sends play, pause, resume, seek or next |
| GET | `{room}/track/` | Resolve the current track with the caller's access |

For example, send `{"action":"seek","position_ms":15000}`. A response includes `current_song`, `playing`, `position_ms`, `updated_at`, `revision` and `expires_at`. Play selects the first queued song if none is selected. Next starts the next queued song or clears playback when the queue is empty. The host client sends Next when the current song ends.

The existing Swagger UI at `/api/docs/` and OpenAPI document at `/api/schema/` include room routes and the pending purchase response.

## WebSocket

Connect to `/ws/listening-rooms/{room}/` on the ASGI server with an access cookie or an Authorization bearer header. Browser origins are checked against configured hosts and the configured frontend origin. Tokens in query strings are unsupported. Membership and JWT validity are checked on connect, on broadcasts and every 15 seconds. Lost access closes the socket with code 4403.

The server sends `{"type":"room.state","server_time":"…","room":{…},"participants":[…],"queue":[…]}`. Clients can request a fresh snapshot with `{"type":"sync"}`. Clients apply the newest revision and, while playing, advance from `position_ms` by the elapsed time since `updated_at` on the server clock. Use `server_time` to estimate clock offset. Resolve audio via the member-only track endpoint. All mutations go through REST. Redis distributes state changes after the database commits. Periodic snapshots recover missed broadcasts. The backend synchronizes state and leaves audio decoding and timing corrections to the client.

Run `uvicorn backend.asgi:application --host 0.0.0.0 --port 8000` with `REDIS_URL` configured. Docker and both proxy examples include ASGI or WebSocket routing as appropriate.

## Payment provider — Deferred

Posting `{"plan_id":"<uuid>"}` to `/api/subscriptions/purchase/` for Duo or Family returns HTTP 202. Example shape:

```json
{"status":"PENDING","payment_id":"<uuid>","subscription_id":"<uuid>","amount":"100000"}
```

An equivalent outstanding request for the same plan and amount reuses the pending payment. No charge or activation occurs. The existing wallet purchase behavior remains available for other plans. The future adapter implements `PaymentProvider`. A future server-side confirmation must authenticate the provider response, match the stored payment and amount, and use a transaction that locks the payment before marking success and setting the subscription start and expiry. Provider credentials, checkout links and bank callbacks are deferred.

## Verification

`python manage.py test listening_rooms subscriptions --noinput` ran 11 tests successfully on temporary PostgreSQL and Redis, including competing joins for the last seat, two WebSocket clients receiving playback state, and a departing member losing socket access. The isolated test settings built tables from current models with local file storage and omitted unrelated trigram indexes. Running the complete migration chain on that PostgreSQL distribution failed because its build lacks `pg_trgm`. This run verifies room behavior and database locking, not full migration application on the deployment environment. Tests create active entitlements as fixtures only.
