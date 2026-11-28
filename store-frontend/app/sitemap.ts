import type {MetadataRoute} from "next";
import {publicApi} from "@/lib/backend";
export const dynamic="force-dynamic";
export default async function sitemap():Promise<MetadataRoute.Sitemap>{
 const urls=await publicApi<string[]>("seo/store/sitemap/");
 return (urls??["https://store.milify.ir/"]).map(url=>({url}));
}
