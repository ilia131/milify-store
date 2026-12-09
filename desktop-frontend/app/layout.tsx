import type { Metadata } from "next";
import Link from "next/link";
import { CreditCard, Music2, Settings } from "lucide-react";
import PwaLink from "../components/PwaLink";
import "./style.css";

export const metadata: Metadata = { title: "Milify Desktop" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="fa" dir="rtl"><body>
    <aside>
      <strong className="brand">میلیفای <span>Desktop</span></strong>
      <nav aria-label="منوی اصلی">
        <Link href="/music"><Music2 size={19} /> موسیقی</Link>
        <Link href="/"><CreditCard size={19} /> اشتراک‌ها</Link>
        <Link href="/settings"><Settings size={19} /> تنظیمات</Link>
      </nav>
      <PwaLink />
    </aside>
    <main>{children}</main>
  </body></html>;
}
