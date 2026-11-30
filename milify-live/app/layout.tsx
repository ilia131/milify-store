import "./style.css";
import { Shell } from "@/components/shell";
import { streams } from "@/lib/service";
export const dynamic = "force-dynamic";
export const metadata = {
  title: "میلی‌فای لایو | اجرای زنده موسیقی",
  description: "کشف اجراها، استودیوها و رویدادهای زندهٔ موسیقی",
};
export default async function Layout({
  children,
}: {
  children: React.ReactNode;
}) {
  const channels = await streams().catch(() => []);
  return (
    <html lang="fa" dir="rtl">
      <body>
        <Shell
          channels={channels.filter((s) => s.status === "live").slice(0, 5)}
        >
          {children}
        </Shell>
      </body>
    </html>
  );
}
