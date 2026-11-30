import type {Metadata} from "next";
import "./style.css";

export const metadata:Metadata = {title:"مدیریت فروشگاه میلی‌فای",robots:{index:false,follow:false}};
export default function Layout({children}:{children:React.ReactNode}) {
  return <html lang="fa" dir="rtl"><body>{children}</body></html>;
}
