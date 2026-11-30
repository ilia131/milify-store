import { SessionGate } from "@/components/session";
import { StreamStudio } from "@/components/studio";
import { demo } from "@/lib/service";
export default function Page() {
  return <SessionGate kind="artist"><StreamStudio demo={demo} whipOrigin={process.env.LIVE_WHIP_ORIGIN} /></SessionGate>;
}
