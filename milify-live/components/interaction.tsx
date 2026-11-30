"use client";
import { useState, useEffect } from "react";
import { Heart, Share2, Send, Smile, MessagesSquare } from "lucide-react";
import { Playback } from "./playback";
import { api } from "@/lib/client";
import { type LiveStream, type ChatMessage, chatSeed } from "@/lib/catalog";
export function FollowButton({ s }: { s: LiveStream }) {
  const [on, set] = useState(false),
    [busy, lock] = useState(false),
    [msg, report] = useState("");
  useEffect(() => {
    if (!s.preview)
      api<{ is_following: boolean }>(
        "artists/" + s.artist.username + "/is-following/",
      )
        .then((v) => set(v.is_following))
        .catch(() => {});
  }, [s]);
  return (
    <>
      <button
        disabled={busy}
        onClick={async () => {
          lock(true);
          try {
            if (s.preview) set(!on);
            else
              set(
                (
                  await api<{ status: string }>(
                    "artists/" + s.artist.username + "/follow/",
                    "POST",
                  )
                ).status === "followed",
              );
          } catch (e) {
            report((e as Error).message);
          } finally {
            lock(false);
          }
        }}
      >
        <Heart size={16} />
        {on ? "دنبال شده" : "دنبال کردن"}
      </button>
      {msg && <small role="alert">{msg}</small>}
    </>
  );
}
export function LiveChat({ s }: { s: LiveStream }) {
  const [rows, set] = useState<ChatMessage[]>(s.preview ? chatSeed : []),
    [message, edit] = useState(""),
    [error, report] = useState(""),
    [busy, lock] = useState(false);
  const path = "broadcasts/" + s.slug + "/chat/";
  useEffect(() => {
    if (s.preview) return;
    let active = true;
    const refresh = () =>
      api<ChatMessage[]>(path)
        .then((v) => {
          if (active) set(v);
        })
        .catch(() => {
          if (active) report("گفت‌وگو در دسترس نیست");
        });
    void refresh();
    const ws = new WebSocket(
      (location.protocol === "https:" ? "wss://" : "ws://") +
        location.host +
        "/ws/" +
        path.replace(/chat\/$/, ""),
    );
    ws.onmessage = () => void refresh();
    const timer = setInterval(() => {
      if (ws.readyState !== WebSocket.OPEN) void refresh();
    }, 5000);
    return () => {
      ws.close();
      active = false;
      clearInterval(timer);
    };
  }, [s.preview, path]);
  return (
    <section className="panel chat">
      <h3>
        <MessagesSquare /> گفت‌وگوی اجرا
      </h3>
      <small>{s.preview ? "گفت‌وگوی آزمایشی" : "پیام‌های اخیر"}</small>
      <div className="messages" role="log">
        {rows.map((m, i) => (
          <p key={i}>
            <strong>{m.name}</strong>{" "}
            <small>
              {m.time.includes("T")
                ? new Date(m.time).toLocaleTimeString("fa-IR")
                : m.time}
            </small>
            <br />
            {m.text}
          </p>
        ))}
      </div>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          if (!message.trim() || busy) return;
          lock(true);
          try {
            set(
              s.preview
                ? [
                    ...rows,
                    {
                      text: message.trim(),
                      name: "شما",
                      time: new Date().toLocaleTimeString("fa-IR"),
                    },
                  ]
                : await api<ChatMessage[]>(path, "POST", {
                    text: message.trim(),
                  }),
            );
            edit("");
            report("");
          } catch (e) {
            report((e as Error).message);
          } finally {
            lock(false);
          }
        }}
      >
        <input
          maxLength={500}
          value={message}
          placeholder="پیام شما…"
          aria-label="پیام"
          onChange={(e) => edit(e.target.value)}
        />
        <button
          type="button"
          aria-label="افزودن شکلک"
          onClick={() => edit((message + "🎵").slice(0, 500))}
        >
          <Smile size={17} />
        </button>
        <button disabled={busy || !message.trim()} aria-label="ارسال پیام">
          <Send size={17} />
        </button>
      </form>
      {error && <small role="alert">{error}</small>}
    </section>
  );
}
export function VideoPlayer({
  s,
  source,
}: {
  s: LiveStream;
  source: string | null;
}) {
  return (
    <div className="player">
      {source ? (
        <Playback
          key={source}
          source={source}
          poster={s.image}
          preview={s.preview}
        />
      ) : (
        <p>
          {s.status === "live"
            ? "منبع پخش در دسترس نیست"
            : "این کانال اکنون در حال پخش نیست"}
        </p>
      )}
      {s.preview && <small>پیش‌نمایش محلی</small>}
    </div>
  );
}
export function Share() {
  const [msg, set] = useState("");
  return (
    <button
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(location.href);
          set("لینک کپی شد");
        } catch {
          set("کپی لینک ممکن نشد");
        }
      }}
    >
      <Share2 size={16} />
      {msg || "اشتراک‌گذاری"}
    </button>
  );
}

export function Reminder({ id, demo }: { id: string; demo: boolean }) {
  const [on, set] = useState(false),
    [msg, report] = useState("");
  return (
    <>
      <button
        onClick={async () => {
          try {
            if (!demo)
              await api("live/reminders/" + id + "/", on ? "DELETE" : "PUT");
            set(!on);
            report(
              demo ? "یادآور در حالت تمرین تغییر کرد." : "درخواست ثبت شد.",
            );
          } catch (e) {
            report((e as Error).message);
          }
        }}
      >
        {on ? "حذف یادآور" : "یادآوری رویداد"}
      </button>
      <small role="status">{msg}</small>
    </>
  );
}
