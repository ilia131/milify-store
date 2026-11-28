import type {Metadata} from "next";
import type {ReactNode} from "react";
import Providers from "./Providers";
import {Header,Footer} from "@/features/store/shell";
import "./globals.css";
export const metadata:Metadata={metadataBase:new URL("https://store.milify.ir"),title:{default:"فروشگاه میلی‌فای",template:"%s | فروشگاه میلی‌فای"},description:"فروشگاه محصولات اختصاصی هنرمندان میلی‌فای."};
export default function Layout({children}:{children:ReactNode}){
 return <html lang="fa" dir="rtl"><body><Providers><Header/><main className="mx-auto min-h-[55vh] w-full max-w-7xl px-4 py-6 md:px-8">{children}</main><Footer/></Providers></body></html>;
}
