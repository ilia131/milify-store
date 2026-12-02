import type {Metadata} from "next";
import type {ReactNode} from "react";
import Providers from "./Providers";
import {Header,Footer,MobileNav} from "@/features/store/shell";
import "./globals.css";
export const metadata:Metadata={metadataBase:new URL("https://store.milify.ir"),title:{default:"فروشگاه میلی‌فای",template:"%s | فروشگاه میلی‌فای"},description:"فروشگاه محصولات اختصاصی هنرمندان میلی‌فای."};
export default function Layout({children}:{children:ReactNode}){
 return <html lang="fa" dir="rtl"><body>
  <svg className="store-brand-filters" width="0" height="0" aria-hidden="true">
   <defs>
    {/* Map the dark tile to brand green and the green mark to white, retaining the original alpha. */}
    <filter id="milify-store-brand-colors" colorInterpolationFilters="sRGB">
     <feColorMatrix type="matrix" values="0 .966851 0 0 .245477  0 .309392 0 0 .758553  0 1.110497 0 0 .133377  0 0 0 1 0"/>
    </filter>
   </defs>
  </svg>
  <Providers><a href="#store-content" className="sr-only focus:not-sr-only focus:absolute focus:start-4 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:p-3">رفتن به محتوای فروشگاه</a><Header/><main id="store-content" tabIndex={-1} className="store-main">{children}</main><Footer/><MobileNav/></Providers></body></html>;
}
