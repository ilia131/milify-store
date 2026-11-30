export const categories = [
  "اجرای زنده",
  "خوانندگی",
  "دی‌جی",
  "هیپ‌هاپ",
  "رپ",
  "پاپ",
  "راک",
  "الکترونیک",
  "تولید موسیقی",
  "گفت‌وگوی موسیقی",
  "پشت صحنه",
] as const;
export type StreamStatus = "offline" | "preparing" | "live" | "ended";
export interface Artist {
  username: string;
  name: string;
  photo: string;
  bio?: string;
  followers?: number;
}
export interface StreamStatistics {
  viewers: number | null;
  total?: number;
}
export interface LiveStream {
  slug: string;
  title: string;
  description: string;
  category: string;
  artist: Artist;
  image: string;
  status: StreamStatus;
  stats: StreamStatistics;
  preview: boolean;
}
export interface LiveEvent {
  artist: string;
  artistName: string;
  preview: boolean;
  id: string;
  title: string;
  image: string;
  date: string;
  status: string;
}
export interface ChatMessage {
  name: string;
  text: string;
  time: string;
}
export type StreamCategory = (typeof categories)[number];
const artists = [
  ["kagan", "کاگان", "Kagan.jpg"],
  ["dorcci", "دورچی", "Dorcci2.jpg"],
  ["sepehr", "سپهر", "hip3.jpg"],
  ["tara", "تارا", "tt2.jpg"],
  ["vinak", "ویناک", "vini2.jpg"],
  ["maya", "مایا راد", "Tijay1.jpg"],
];
const titles = [
  "شبِ استودیو با کاگان",
  "فرکانس بنفش؛ اجرای زنده",
  "پشت صحنهٔ یک ترک",
  "میکس نیمه‌شب",
  "بداهه در استودیو",
  "ریتم‌های تازه",
];
export const samples: LiveStream[] = artists.map(
  ([username, name, file], i) => ({
    slug: username + "-session",
    title: titles[i],
    description: "اجرای صمیمی و گفت‌وگو دربارهٔ موسیقی با همراهان استودیو.",
    category: categories[[8, 3, 10, 2, 4, 7][i]],
    artist: { username, name, photo: "/art/" + file },
    image: "/art/" + file,
    status: "live",
    stats: { viewers: [2410, 1830, 965, 810, 614, 320][i] },
    preview: true,
  }),
);
export const events: LiveEvent[] = samples.slice(1, 4).map((s, i) => ({
  id: s.slug,
  artist: s.artist.username,
  artistName: s.artist.name,
  preview: true,
  title: "کنسرت " + s.artist.name,
  image: s.image,
  date: ["جمعه · ۲۱:۰۰", "شنبه · ۲۰:۰۰", "دوشنبه · ۲۲:۰۰"][i],
  status: "برنامهٔ نمونه",
}));
export const chatSeed: ChatMessage[] = [
  { name: "سارا", text: "چه اجرای خوبی! 🎧", time: "۲۱:۰۲" },
  { name: "آرمان", text: "منتظر قطعهٔ بعدی هستم", time: "۲۱:۰۴" },
];
export const count = (n: number | null) =>
  n === null
    ? "—"
    : new Intl.NumberFormat("fa-IR", { notation: "compact" }).format(n);
