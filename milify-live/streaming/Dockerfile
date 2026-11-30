FROM bluenviron/mediamtx:1.21.4 AS media
FROM alpine:3.23
RUN apk add --no-cache curl ca-certificates
COPY --from=media /mediamtx /usr/local/bin/mediamtx
COPY event /hooks/event
COPY mediamtx.yml /mediamtx.yml
USER 65534:65534
ENTRYPOINT ["mediamtx","/mediamtx.yml"]
