# Milify Live Phase 3

The old shell always showed login, the studio rendered for all visitors, and camera permission was disconnected from broadcast creation. The browser now restores the shared cookie session, hides artist controls from listeners, routes authenticated users away from login, and leaves broadcast ownership enforcement in Django. The camera workflow requests permissions before making a broadcast mutation. The existing RTMP workflow remains an explicit source option.

| Area | Implemented | Tested locally | PostgreSQL | Deployment | Production verified |
| --- | --- | --- | --- | --- | --- |
| Session, login, refresh, logout | Yes | Cookie and CSRF API tests with SQLite. Browser routing tested with intercepted API | Pending | Pending | Pending |
| Artist role and ownership | Yes | Listener and second-artist API denial tested. Studio gate tested in Chromium | Pending | Pending | Pending |
| Camera and microphone | Yes | Chromium synthetic media tested preview, denial, mute and track cleanup | N/A | Pending Android and iOS | Pending |
| Direct WHIP publishing | Conditional | Build and configuration gate checked. Real media delivery pending | N/A | Pending ICE, HTTPS, authorized ingest and HLS audio validation | Pending |

The role check reuses the active user and existing Artist relationship. No separate approval flag exists in the inspected model. The new Live login and refresh endpoints reuse Django JWT cookie behavior and do not return credentials in their JSON bodies. Stream keys remain in memory and go to WHIP in an authorization header. Authenticated browser state does not use localStorage.

Changed backend areas include access, auth, preferences/session, routing, broadcast permissions and the MediaMTX publish check. Changed frontend areas include the shared shell/session, login/studio routes, API client, camera and publishing controls. Tests cover both layers. The four existing Live reports have been updated.

Validation commands included npm run build, npm run typecheck, npm run lint, npm test, python tests/studio_session.py, and python -m django test live_events with isolated SQLite settings and an in-memory Channels layer. Seventeen Django tests passed. The two existing PostgreSQL row-lock tests were skipped on SQLite. The standalone MediaMTX configuration still has webrtc disabled. Production services, firewall and database were not changed.
