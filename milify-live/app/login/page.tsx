import { AuthForm } from "@/components/auth";
import { SessionGate } from "@/components/session";
import { demo } from "@/lib/service";
export default async function Page({searchParams}:{searchParams:Promise<{next?:string}>}) {
  const {next}=await searchParams;
  return <SessionGate kind="guest" next={next}><AuthForm mode="login" enabled={!demo} next={next}/></SessionGate>;
}
