import Link from "next/link";
import { ArrowLeft } from "lucide-react";

export default function NotFound() {
  return <section className="store-card store-payment-result">
    <h1 className="store-page-title">صفحه پیدا نشد</h1>
    <Link className="store-button store-button-primary w-fit" href="/">بازگشت به فروشگاه <ArrowLeft size={18} aria-hidden/></Link>
  </section>;
}
