"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";

type InstallEvent = Event & {
  prompt: () => Promise<{ outcome: "accepted" | "dismissed" }>;
};

export default function PWARegister() {
  const path = usePathname();
  const [prompt, setPrompt] = useState<InstallEvent>();
  const [installed, setInstalled] = useState(false);
  const [ios, setIos] = useState(false);

  useEffect(() => {
    if ("serviceWorker" in navigator) void navigator.serviceWorker.register("/sw.js").catch(() => {});
    const standalone = window.matchMedia("(display-mode: standalone)");
    const safari = navigator as Navigator & { standalone?: boolean };
    const sync = () => setInstalled(standalone.matches || safari.standalone === true);
    const offer = (event: Event) => { event.preventDefault(); setPrompt(event as InstallEvent); };
    const complete = () => { setInstalled(true); setPrompt(undefined); };
    sync();
    setIos(/iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1));
    standalone.addEventListener("change", sync);
    window.addEventListener("beforeinstallprompt", offer);
    window.addEventListener("appinstalled", complete);
    return () => {
      standalone.removeEventListener("change", sync);
      window.removeEventListener("beforeinstallprompt", offer);
      window.removeEventListener("appinstalled", complete);
    };
  }, []);

  if (path !== "/settings") return null;
  return (
    <div dir="rtl" className="mx-auto max-w-[440px] p-4 text-sm">
      {installed ? "میلیفای به‌صورت نصب‌شده باز است." : prompt ? (
        <button className="rounded-lg bg-green-400 px-4 py-2 text-black" onClick={async () => {
          setPrompt(undefined);
          try {
            if ((await prompt.prompt()).outcome === "accepted") setInstalled(true);
          } catch {
            // Browser installation may still be available from its own menu.
          }
        }}>نصب میلیفای</button>
      ) : ios ? "برای نصب، در Safari از منوی Share گزینهٔ Add to Home Screen را انتخاب کنید."
        : "اگر مرورگر از نصب پشتیبانی کند، گزینهٔ نصب در منوی مرورگر در دسترس است."}
    </div>
  );
}
