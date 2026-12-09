import PwaLink from "../../components/PwaLink";

export default function Settings() {
  return <>
    <h1>تنظیمات</h1>
    <section className="panel">
      <h2>نسخهٔ وب و نصب برنامه</h2>
      <PwaLink />
      <p>در نسخهٔ اصلی، اگر گزینهٔ نصب ظاهر شد آن را انتخاب کنید. در iOS، سایت را در Safari باز کنید و از منوی Share گزینهٔ Add to Home Screen را بزنید.</p>
      <p>اگر میلیفای را قبلاً نصب کرده‌اید، آن را از صفحهٔ اصلی دستگاه باز کنید. اگر نشست نسخهٔ وب منقضی شده است، در همان سایت وارد شوید.</p>
    </section>
  </>;
}
