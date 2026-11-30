# Milify Live API

The Django API uses the existing Milify JWT. Browser mutations using cookies require the CSRF token returned by the session endpoint. Public list and detail calls omit private broadcasts. Artists can read and manage their own private metadata.

| Method | Path | Contract |
| --- | --- | --- |
| GET | /api/live/session/ | Returns masked CSRF token and authentication state |
| POST | /api/jwt/create/, /api/jwt/refresh/, /api/logout/ | Existing cookie session endpoints |
| POST | /api/users/, /api/users/reset_password/ | Existing registration and password reset |
| GET, POST | /api/broadcasts/ | Paginated list filtered by category and status. Create with title, category, optional description, public flag and multipart thumbnail |
| GET, PATCH | /api/broadcasts/{uuid}/ | Read metadata and counters or update editable metadata as the owner |
| POST | /api/broadcasts/{uuid}/rotate-key/ | Owner obtains new publish credential once |
| POST | /api/broadcasts/{uuid}/start/ | Move offline broadcast to preparing |
| POST | /api/broadcasts/{uuid}/end/ | End a preparing or live session |
| GET, POST | /api/broadcasts/{uuid}/chat/ | Recent 60 messages. Authenticated live participants submit a text field up to 500 characters |
| POST | /api/broadcasts/{uuid}/moderate/ | Owner submits username and mode of mute, ban or restore |
| GET | /api/live-events/ | Existing paginated events. Live frontend selects upcoming public online events |
| GET, PUT | /api/live/preferences/ | Read and set notify_broadcasts |
| PUT, DELETE | /api/live/reminders/{uuid}/ | Create or remove a personal event reminder |
| GET, POST | /api/artists/{uuid}/is-following/, /api/artists/{uuid}/follow/ | Existing relationship lookup and toggle |
| WS | /ws/broadcasts/{uuid}/ | Public broadcast invalidation event chat.changed. Client reloads authorized REST history |
| POST | /api/broadcast-media-auth/, /api/broadcast-media-event/ | Internal MediaMTX authorization and lifecycle hooks |

Media events require a server-only bearer token. Observer counters measure MediaMTX playback sessions. They do not measure unique people. Media credentials never appear in discovery serializers.
