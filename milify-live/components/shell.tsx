"use client";
import Link from "next/link";
import {useState} from "react";
import {api} from "@/lib/client";
import {useSession} from "./session";
import { useRouter, usePathname } from "next/navigation";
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
  { url: "/dashboard/live", label: "استودیوی پخش", Icon: Podcast },
];
export function Shell({
  children,
  channels,
}: {
  children: React.ReactNode;
  channels: LiveStream[];
}) {
  const path = usePathname();
  const router = useRouter();
  const {user,pending,error,clear}=useSession();
  const [busy,lock]=useState(false);
  const [note,report]=useState("");
  const links=nav.filter(item=>item.Icon!==Podcast||user?.can_broadcast);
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
        {user ? <button className="account" disabled={busy} onClick={async ()=>{
          lock(true);
          try {await api("logout/","POST");clear();router.replace("/");}
          catch {report("خروج انجام نشد. دوباره تلاش کنید.");}
          finally {lock(false);}
        }}>خروج</button> : !pending&&!error&&<Link className="account" href="/login"><UserRound size={17}/> ورود</Link>}
        {(note||error)&&<small role="alert">{note||error}</small>}
      </header>
      <aside>
        <small>مرور پلتفرم</small>
        <nav>
          {links.map(({ url, label, Icon }) => (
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
        {links.map(({ url, label, Icon }) => (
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
