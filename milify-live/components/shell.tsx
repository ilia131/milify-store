"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Compass,
  LayoutGrid,
  CalendarDays,
  Podcast,
  Search,
  UserRound,
  AudioLines,
} from "lucide-react";
import { type LiveStream } from "@/lib/catalog";
const nav = [
  { url: "/", label: "کشف اجراها", Icon: Compass },
  { url: "/categories", label: "دسته‌بندی‌ها", Icon: LayoutGrid },
  { url: "/events", label: "رویدادها", Icon: CalendarDays },
  { url: "/studio", label: "استودیوی پخش", Icon: Podcast },
];
export function Shell({
  children,
  channels,
}: {
  children: React.ReactNode;
  channels: LiveStream[];
}) {
  const path = usePathname();
  return (
    <>
      <header>
        <Link className="brand" href="/">
          <AudioLines /> میلی‌فای <b>LIVE</b>
        </Link>
        <form action="/search" className="search">
          <Search size={18} />
          <input
            aria-label="جست‌وجو"
            name="q"
            placeholder="جست‌وجوی اجرا، هنرمند و رویداد…"
          />
        </form>
        <Link className="account" href="/login">
          <UserRound size={17} /> ورود
        </Link>
      </header>
      <aside>
        <small>مرور پلتفرم</small>
        <nav>
          {nav.map(({ url, label, Icon }) => (
            <Link
              key={url}
              className={url === path ? "selected" : ""}
              href={url}
            >
              <Icon size={19} />
              {label}
            </Link>
          ))}
        </nav>
        <hr />
        <small>کانال‌های زنده</small>
        {channels.map((s) => (
          <Link key={s.slug} className="channel" href={"/live/" + s.slug}>
            {s.artist.photo && <img src={s.artist.photo} alt="" />}
            {s.artist.name}
            <i />
          </Link>
        ))}
      </aside>
      <main>{children}</main>
      <nav className="mobile">
        {nav.map(({ url, label, Icon }) => (
          <Link key={url} href={url} className={path === url ? "selected" : ""}>
            <Icon size={18} />
            {label}
          </Link>
        ))}
        <Link href="/search">
          <Search size={18} />
          جست‌وجو
        </Link>
      </nav>
    </>
  );
}
