import {notFound,redirect} from "next/navigation";
import {AdminShell} from "../../components/shell";
import {sections} from "../../lib/resources";

export default async function Page({params,searchParams}:{params:Promise<{segments?:string[]}>;searchParams:Promise<Record<string,string|string[]>>}) {
  const {segments=[]}=await params;
  if(!segments.length) redirect("/dashboard");
  const [section,id]=segments;
  if(segments.length>2 || (!["dashboard","login","settings"].includes(section)&&!Object.hasOwn(sections,section))
    || (id && ["dashboard","login","settings"].includes(section))) notFound();
  const search=await searchParams;
  const query=Object.fromEntries(Object.entries(search).filter(([key,value])=>
    ["search","artist","store","user","product"].includes(key)&&typeof value==="string")) as Record<string,string>;
  return <AdminShell key={segments.join("/")} section={section} id={id} query={query}/>;
}
