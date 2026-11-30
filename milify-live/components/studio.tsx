"use client";
import { useEffect, useState } from "react";
import { Radio, Copy, Camera } from "lucide-react";
import { StudioChat } from "./studio-chat";
import { BrowserCamera } from "./camera";
import { api } from "@/lib/client";
import { categories } from "@/lib/catalog";
type Stage =
  "offline" | "preparing" | "connecting" | "live" | "ending" | "error";
const labels: Record<Stage, string> = {
  offline: "آفلاین",
  preparing: "آماده‌سازی",
  connecting: "در انتظار سیگنال",
  live: "در حال پخش",
  ending: "در حال پایان",
  error: "خطا",
};
export function StreamStudio({ demo, whipOrigin }: { demo: boolean; whipOrigin?: string }) {
  const [stage, set] = useState<Stage>("offline"),
    [id, identify] = useState(""),
    [key, setKey] = useState(""),
    [views, stats] = useState<{
      viewers: number;
      peak_viewers: number;
      total_views: number;
    } | null>(null),
    [msg, report] = useState(""),
    [file, upload] = useState<File | null>(null),
    [poster, preview] = useState("");
  useEffect(() => {
    return () => {
      if (poster) URL.revokeObjectURL(poster);
    };
  }, [poster]);
  useEffect(() => {
    if (stage !== "connecting" && (demo || stage !== "live")) return;
    if (demo) {
      const t = setTimeout(() => set("live"), 1000);
      return () => clearTimeout(t);
    }
    const t = setInterval(
      () =>
        api<{
          status: string;
          viewers: number;
          peak_viewers: number;
          total_views: number;
        }>("broadcasts/" + id + "/")
          .then((b) => {
            stats(b);
            if (b.status === "live") set("live");
            if (b.status === "ended") set("offline");
          })
          .catch(() => report("بررسی اتصال ممکن نشد")),
      3000,
    );
    return () => clearInterval(t);
  }, [id, stage, demo]);
  const locked = !["offline", "error"].includes(stage);
  return (
    <>
      <h1>استودیوی پخش</h1>
      <small>{demo ? "حالت تمرین محلی" : "مدیریت نشست هنرمند"}</small>
      <div className="studio">
        <form
          className="panel"
          onSubmit={async (e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            if (!file) data.delete("thumbnail");
            set("preparing");
            report("");
            try {
              if (!demo) {
                const row = await api<{ id: string }>(
                  "broadcasts/",
                  "POST",
                  data,
                );
                identify(row.id);
                const result = await api<{ key: string }>(
                  "broadcasts/" + row.id + "/rotate-key/",
                  "POST",
                );
                setKey(result.key);
                await api("broadcasts/" + row.id + "/start/", "POST");
              }
              set("connecting");
            } catch (e) {
              report((e as Error).message);
              set("error");
            }
          }}
        >
          <label>
            عنوان اجرا
            <input name="title" required maxLength={160} disabled={locked} />
          </label>
          <label>
            سبک موسیقی
            <select name="category" disabled={locked}>
              {categories.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            توضیحات
            <textarea name="description" maxLength={3000} disabled={locked} />
          </label>
          <label>
            دسترسی
            <select name="public" disabled={locked}>
              <option value="true">عمومی</option>
              <option value="false">خصوصی</option>
            </select>
          </label>
          <label>
            تصویر اجرا
            <input
              name="thumbnail"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              disabled={locked}
              onChange={(e) => {
                const image = e.target.files?.[0] || null;
                upload(image);
                preview(image ? URL.createObjectURL(image) : "");
              }}
            />
          </label>
          <button className="primary" disabled={locked}>
            <Radio size={17} />
            شروع {demo ? "تمرین" : "نشست"}
          </button>
        </form>
        <section className="panel">
          <div className="preview">
            {poster ? (
              <img src={poster} alt="پیش‌نمایش تصویر اجرا" />
            ) : (
              <Camera size={44} />
            )}
          </div>
          <h2 role="status">{labels[stage]}</h2>
          <p>
            کلید پخش <b dir="ltr">••••••••</b>
          </p>
          <button
            disabled={!key && !demo}
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(
                  key || "DEMO-NOT-A-STREAM-KEY",
                );
                report("کپی شد");
              } catch {
                report("کپی ممکن نشد");
              }
            }}
          >
            <Copy size={15} />
            کپی کلید
          </button>{" "}
          <button
            disabled={!["connecting", "live"].includes(stage)}
            onClick={async () => {
              set("ending");
              try {
                if (!demo) await api("broadcasts/" + id + "/end/", "POST");
                setKey("");
                set("offline");
              } catch (e) {
                report((e as Error).message);
                set("error");
              }
            }}
          >
            پایان اجرا
          </button>
          {id && <p dir="ltr">{id}</p>}
          <p>
            بینندگان فعلی · {views?.viewers ?? "—"}
            <br />
            اوج هم‌زمان · {views?.peak_viewers ?? "—"}
            <br />
            بازدیدها · {views?.total_views ?? "—"}
          </p>
          <p role="status">{msg}</p>
        </section>
      </div>
      <BrowserCamera origin={whipOrigin} id={id} streamKey={key} active={["connecting", "live"].includes(stage)} />
      <StudioChat id={id} demo={demo} />
    </>
  );
}
