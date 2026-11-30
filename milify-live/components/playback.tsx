"use client";
import { useEffect, useRef, useState } from "react";
import type Hls from "hls.js";
export function Playback({
  source,
  poster,
  preview,
}: {
  source: string;
  poster: string;
  preview: boolean;
}) {
  const element = useRef<HTMLVideoElement>(null),
    engine = useRef<Hls | null>(null);
  const [levels, setLevels] = useState<number[]>([]),
    [error, fail] = useState(false);
  useEffect(() => {
    const video = element.current;
    if (!video) return;
    let active = true;
    if (preview || video.canPlayType("application/vnd.apple.mpegurl"))
      video.src = source;
    else
      import("hls.js")
        .then(({ default: Hls }) => {
          if (!active) return;
          if (!Hls.isSupported()) {
            fail(true);
            return;
          }
          const hls = new Hls();
          engine.current = hls;
          hls.on(Hls.Events.MANIFEST_PARSED, () =>
            setLevels(hls.levels.map((l) => l.height)),
          );
          hls.on(Hls.Events.ERROR, (_, data) => {
            if (data.fatal) fail(true);
          });
          hls.loadSource(source);
          hls.attachMedia(video);
        })
        .catch(() => fail(true));
    return () => {
      active = false;
      engine.current?.destroy();
      engine.current = null;
      video.removeAttribute("src");
      video.load();
    };
  }, [source, preview]);
  return error ? (
    <p role="alert">پخش این منبع ممکن نیست.</p>
  ) : (
    <>
      <video
        controls
        playsInline
        loop={preview}
        ref={element}
        poster={poster}
        onError={() => fail(true)}
      />
      {levels.length > 1 && (
        <select
          className="quality"
          aria-label="کیفیت پخش"
          defaultValue="-1"
          onChange={(e) => {
            if (engine.current)
              engine.current.currentLevel = Number(e.target.value);
          }}
        >
          <option value="-1">خودکار</option>
          {levels.map((height, i) => (
            <option value={i} key={i}>
              {height}p
            </option>
          ))}
        </select>
      )}
    </>
  );
}
