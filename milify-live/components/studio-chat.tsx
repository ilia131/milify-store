"use client";
import { useState, useEffect } from "react";
import { api } from "@/lib/client";
import { chatSeed, type ChatMessage } from "@/lib/catalog";
export function StudioChat({ id, demo }: { id: string; demo: boolean }) {
  const [rows, set] = useState<ChatMessage[]>(demo ? chatSeed : []),
    [note, report] = useState(""),
    [mode, choose] = useState("mute"),
    [name, pick] = useState("");
  useEffect(() => {
    if (!id || demo) return;
    let active = true;
    const update = () =>
      api<ChatMessage[]>("broadcasts/" + id + "/chat/")
        .then((r) => {
          if (active) set(r);
        })
        .catch(() => {
          if (active) report("دریافت پیام‌ها ممکن نشد");
        });
    void update();
    const t = setInterval(update, 5000);
    return () => {
      active = false;
      clearInterval(t);
    };
  }, [id, demo]);
  return (
    <section className="panel">
      <h3>مدیریت گفت‌وگو</h3>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            if (!demo)
              await api("broadcasts/" + id + "/moderate/", "POST", {
                username: name,
                mode,
              });
            report(
              demo ? "این اقدام در حالت تمرین ثبت شد." : "تغییر دسترسی ثبت شد.",
            );
          } catch (e) {
            report((e as Error).message);
          }
        }}
      >
        <label>
          شرکت‌کننده
          <select value={name} onChange={(e) => pick(e.target.value)}>
            <option value="">انتخاب کنید</option>
            {[...new Set(rows.map((m) => m.name))].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <label>
          اقدام
          <select value={mode} onChange={(e) => choose(e.target.value)}>
            <option value="mute">سکوت ۱۰ دقیقه‌ای</option>
            <option value="ban">مسدود کردن</option>
            <option value="restore">بازگرداندن دسترسی</option>
          </select>
        </label>
        <button disabled={!name}>اعمال تغییر</button>
      </form>
      <small role="status">{note}</small>
    </section>
  );
}
