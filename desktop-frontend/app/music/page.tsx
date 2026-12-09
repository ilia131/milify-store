"use client";

import { useEffect, useRef, useState } from "react";
import { AdScheduler } from "../../../frontend/entities/artist/hooks/ads/AdScheduler";
import { api, currentSession, type Entitlement } from "../../lib/api";

type Track = { unique_id: string; title: string; artistname: string; track_url: string | null };
type Ad = { id: string; title: string; video: string | null; duration: number; target_url: string };

export default function Music() {
  const [tracks, setTracks] = useState<Track[]>([]);
  const [current, setCurrent] = useState(0);
  const [ad, setAd] = useState<{ item: Ad; session_id: string }>();
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");
  const scheduler = useRef(new AdScheduler());
  const advancing = useRef(false);
  const audio = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    let mounted = true;
    void currentSession().then(() => api<Track[]>("fresh-tracks/")).then((rows) => {
      if (mounted) setTracks(rows.filter((track) => track.track_url));
    }).catch((failure: Error) => {
      if (mounted) setError(failure.message);
    });
    return () => { mounted = false; };
  }, []);

  async function advance(next: number, ended: boolean) {
    if (advancing.current || ad || next < 0 || next >= tracks.length) return;
    advancing.current = true;
    audio.current?.pause();
    try {
      const access = await api<Entitlement>("subscriptions/listening-entitlement/");
      if (!access.audio_ad_free) {
        const engine = scheduler.current;
        if (ended) engine.registerSong();
        else engine.registerSkip();
        if (ended ? engine.shouldShowAdForSong() : engine.shouldShowAdForSkip()) {
          const ads = (await api<Ad[]>("ads/advertisements/?placement=PLAYER&ad_type=VIDEO"))
            .filter((item) => item.video);
          const item = ads[Math.floor(Math.random() * ads.length)];
          if (item) {
            const session_id = crypto.randomUUID();
            await api(`ads/advertisements/${item.id}/impression/`, { session_id });
            if (ended) engine.completeSongAdCycle();
            else engine.completeSkipAdCycle();
            setAd({ item, session_id });
          }
        }
      }
    } catch {
      // Delivery failures leave playback available. The server still controls campaign billing.
    } finally {
      setCurrent(next);
      setPlaying(true);
      advancing.current = false;
    }
  }

  function finishAd(completed: boolean, seconds: number) {
    if (!ad) return;
    if (completed) {
      void api(`ads/advertisements/${ad.item.id}/impression/`, {
        session_id: ad.session_id, completed, watched_percentage: 100, watched_seconds: Math.floor(seconds),
      }).catch(() => {});
    }
    setAd(undefined);
  }

  const track = tracks[current];
  return <>
    <h1>موسیقی</h1>
    {error && <p role="alert">{error}</p>}
    {ad ? <section className="panel">
      <h2>تبلیغ · {ad.item.title}</h2>
      <video src={ad.item.video ?? undefined} autoPlay controls playsInline
        onEnded={(event) => finishAd(true, event.currentTarget.currentTime)}
        onError={() => finishAd(false, 0)} />
      {ad.item.target_url && /^https?:\/\//i.test(ad.item.target_url) &&
        <a href={ad.item.target_url} target="_blank" rel="noreferrer"
          onClick={() => void api(`ads/advertisements/${ad.item.id}/click/`, { session_id: ad.session_id }).catch(() => {})}>صفحهٔ تبلیغ</a>}
    </section> : track && <section className="panel">
      <h2>{track.title}</h2>
      <p>{track.artistname}</p>
      <audio key={track.unique_id} ref={audio} controls autoPlay={playing}
        src={`/api/player/${track.unique_id}/stream/`}
        onEnded={() => void advance(current + 1, true)}
        onError={() => setError("پخش آهنگ ممکن نشد.")} />
    </section>}
    <ol className="stack">
      {tracks.map((item, index) => <li key={item.unique_id}><button disabled={!!ad || index === current}
        onClick={() => { setError(""); void advance(index, false); }}>{item.title}</button></li>)}
    </ol>
  </>;
}
