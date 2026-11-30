import { AuthForm } from "@/components/auth";
import { demo } from "@/lib/service";
export default function Page() {
  return <AuthForm mode="register" enabled={!demo} />;
}
