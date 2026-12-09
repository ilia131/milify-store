import { Smartphone } from "lucide-react";

export default function PwaLink() {
  return <a className="pwa" href="https://milify.ir"
    title="نسخه اصلی میلیفای را برای پخش یا نصب باز کنید">
    <Smartphone size={20} aria-hidden /> ورود به نسخه وب و PWA میلیفای
  </a>;
}
