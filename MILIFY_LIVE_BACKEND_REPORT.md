# Milify Live backend

The implementation extends live_events and reuses the existing Artist, UserListener, LiveEvent, FollowArtist and UserNotification models. Broadcast owns metadata and lifecycle. BroadcastMessage and BroadcastRestriction hold chat history and moderation. BroadcastViewer deduplicates media sessions. LiveNotificationPreference and EventReminder add opt-out and scheduled reminders. The two additive migrations are 0003 and 0004.

Artist ownership gates mutations. Database row locks serialize lifecycle and metric changes. Ingest credentials are hashed and rotation returns the plaintext once to the owner. MediaMTX resolves publish and read permissions and authenticated hooks drive broadcast status. Only public live broadcasts have media read authorization. Private broadcast playback remains pending. Chat uses Django Channels with a REST fallback. Redis is provided by the existing deployment configuration.

Existing ticket and wallet tests and new broadcast tests ran on a focused SQLite settings profile. Fourteen passed and two PostgreSQL locking tests skipped. Django project check ran and reported 41 model warnings. A focused migration dry run found no missing changes for live_events. Full PostgreSQL migration execution and production Redis validation remain pending.

A real local FFmpeg broadcast passed through RTMP and MediaMTX. An HLS client decoded video and audio. Django reported live, then ended after signal loss, with a peak of one viewer.

## Phase 3

The shared artist check gates broadcast mutations and media publishing. Ownership continues to gate object writes. The Live session API returns role information derived from the Django account. Live-specific cookie login and refresh reuse existing JWT behavior and strip token response bodies. Existing authentication endpoints are preserved. No schema changes are required.
