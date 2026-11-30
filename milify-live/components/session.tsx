"use client";
import {createContext,useCallback,useContext,useEffect,useRef,useState} from "react";
import {useRouter} from "next/navigation";
import {currentUser,type LiveUser} from "@/lib/client";

type State = { user: LiveUser | null; pending: boolean; error: string };
const SessionContext = createContext<State & { sync: (restore?: boolean) => Promise<LiveUser | null>; clear: () => void } | null>(null);
export function useSession() {
  const state = useContext(SessionContext);
  if (!state) throw Error("SessionProvider missing");
  return state;
}
export function SessionProvider({children,demo}:{children:React.ReactNode;demo:boolean}) {
  const [state,set] = useState<State>({user:null,pending:!demo,error:""});
  const revision = useRef(0);
  const clear = useCallback(() => {
    revision.current++;
    set({user:null,pending:false,error:""});
  },[]);
  const sync = useCallback(async (restore=true) => {
    if(demo)return null;
    const check = ++revision.current;
    try {
      const user = await currentUser(restore);
      if(check===revision.current)set({user,pending:false,error:""});
      return user;
    } catch (error) {
      if(check===revision.current)set({user:null,pending:false,error:"بررسی نشست ممکن نشد."});
      throw error;
    }
  },[demo]);
  useEffect(()=>{
    const checks=revision;
    const reload=()=>void sync().catch(()=>{});
    reload();
    window.addEventListener("focus",reload);
    window.addEventListener("milify:expired",clear);
    return ()=>{
      checks.current++;
      window.removeEventListener("focus",reload);
      window.removeEventListener("milify:expired",clear);
    };
  },[sync,clear]);
  return <SessionContext.Provider value={{...state,sync,clear}}>{children}</SessionContext.Provider>;
}

export function destination(user:LiveUser, next?:string) {
  const studio = next === "/studio" || next === "/dashboard/live";
  if (studio && user.can_broadcast) return next!;
  return user.can_broadcast ? "/dashboard/live" : "/";
}

export function SessionGate({children,kind,next}:{children:React.ReactNode;kind:"artist"|"guest";next?:string}) {
  const {user,pending,error}=useSession();
  const router=useRouter();
  const target=kind==="guest"&&user ? destination(user,next)
    : kind==="artist"&&!user ? "/login?next=%2Fdashboard%2Flive" : null;
  useEffect(()=>{if(!pending&&!error&&target)router.replace(target);},[error,pending,router,target]);
  if(error)return <p role="alert">{error}</p>;
  if(pending||target)return <p role="status">در حال بررسی نشست…</p>;
  if(kind==="artist"&&!user?.can_broadcast)return <p role="alert">استودیو فقط برای حساب هنرمند فعال است.</p>;
  return children;
}
