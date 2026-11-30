# Milify Live deployment

Run the standalone Next app on port 3005. The same Milify Django installation serves JWT, CSRF, artists, notifications, broadcasts and events. Run the backend under ASGI with its existing Redis channel layer. Add the Live HTTPS origin to the existing CSRF and CORS configuration and route WebSocket upgrades for /ws/broadcasts/ to ASGI. Keep the MediaMTX authorization and lifecycle endpoint ingress private.

## Configuration names

- Next.js build and runtime LIVE_API_ORIGIN
- Next.js runtime LIVE_HLS_ORIGIN
- MediaMTX LIVE_MEDIA_AUTH_URL, LIVE_MEDIA_EVENT_URL, LIVE_MEDIA_HOOK_TOKEN and LIVE_WEB_ORIGIN
- Django LIVE_MEDIA_HOOK_TOKEN, DJANGO_ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, CORS_ALLOWED_ORIGINS and REDIS_URL

Set LIVE_HLS_ORIGIN to an HTTPS playback origin reachable by browsers. The media service binds RTMP and HLS to loopback in the example. Supply a controlled RTMP or RTMPS ingress and a TLS reverse proxy for HLS. The Django internal origin must be reachable from the media container.

```sh
python manage.py migrate --plan
python manage.py migrate live_events
python manage.py check
cd milify-live
npm ci
npm run build
npm start
```

Run the media service from milify-live/streaming with docker compose config followed by docker compose up -d --build. Schedule python manage.py send_live_reminders every minute. Monitor failed lifecycle callbacks and review viewer counts after media-server interruption. Before public launch, verify TLS, cookie refresh, Redis fan-out, reconnect behavior, and authorization with staging OBS and multiple browser clients. Recording requires dedicated storage and retention policy. WebRTC, transcoding and private video authorization require additional configuration and implementation.

## Browser camera pilot

The studio can preview camera and microphone over HTTPS. Setting the frontend runtime variable LIVE_WHIP_ORIGIN enables the publish action for an active session. Use an HTTPS WHIP endpoint controlled by Milify. Proxy POST and DELETE to MediaMTX WebRTC with auth headers and allow the frontend origin, including access to the Location response header. Configure ICE candidates and a reachable UDP port or TURN. Keep MediaMTX HTTP authorization and the Django lifecycle hook enabled. The studio continues to rely on Django's confirmed lifecycle state.

The stock deployment leaves WebRTC disabled. Validate candidate reachability, authenticated publish, H.264 and Opus playback compatibility, and stopping on Android and iOS before turning the pilot on. The existing MPEG-TS HLS profile requires a compatible audio pipeline for WebRTC sources. Use a separately validated fMP4 HLS profile or transcode audio to AAC where needed.
