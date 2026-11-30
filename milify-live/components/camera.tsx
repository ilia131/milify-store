"use client";
import {useEffect,useRef,useState} from "react";

type Props={origin?:string; id:string; streamKey:string; active:boolean};
export function BrowserCamera({origin,id,streamKey,active}:Props){
  const video=useRef<HTMLVideoElement>(null);
  const [media,setMedia]=useState<MediaStream>();
  const [facing,select]=useState("user");
  const [muted,mute]=useState(false);
  const [busy,lock]=useState(false);
  const [connected,connect]=useState(false);
  const [note,report]=useState("");
  const captureRequest=useRef<AbortController|null>(null);
  useEffect(()=>()=>captureRequest.current?.abort(),[]);
  const publishing=useRef<AbortController|null>(null);
  useEffect(()=>{
    if(video.current)video.current.srcObject=media??null;
    return ()=>media?.getTracks().forEach(track=>track.stop());
  },[media]);
  useEffect(()=>()=>{publishing.current?.abort()},[active,id]);

  async function capture(){
    const request=new AbortController();
    captureRequest.current=request;
    lock(true);
    report("");
    try{
      if(!navigator.mediaDevices)throw Error();
      const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:facing},audio:true});
      if(request.signal.aborted){stream.getTracks().forEach(track=>track.stop());return;}
      setMedia(stream);
      mute(false);
    }catch{report("دسترسی به دوربین یا میکروفون ممکن نشد. مجوزهای مرورگر را بررسی کنید.");}
    finally{if(!request.signal.aborted)lock(false);}
  }

  async function publish(){
    if(!media||!origin||!active||!streamKey||(publishing.current&&!publishing.current.signal.aborted))return;
    const controller=new AbortController();
    publishing.current=controller;
    const peer=new RTCPeerConnection();
    let resource:URL|undefined;
    const auth={Authorization:"Basic "+btoa("broadcast:"+streamKey)};
    controller.signal.addEventListener("abort",()=>{
      peer.onconnectionstatechange=null;
      peer.close();
      connect(false);
      if(resource) void fetch(resource,{method:"DELETE",headers:auth,keepalive:true}).catch(()=>{});
    },{once:true});
    lock(true);
    try{
      const videoTransceiver=peer.addTransceiver(media.getVideoTracks()[0],{direction:"sendonly",streams:[media]});
      const codecs=RTCRtpSender.getCapabilities("video")?.codecs.filter(codec=>codec.mimeType==="video/H264");
      if(codecs?.length)videoTransceiver.setCodecPreferences?.(codecs);
      for(const track of media.getAudioTracks())peer.addTrack(track,media);
      await peer.setLocalDescription(await peer.createOffer());
      if(peer.iceGatheringState!=="complete") await new Promise<void>((resolve)=>{
        const timeout=setTimeout(done,5000);
        function done(){clearTimeout(timeout);peer.removeEventListener("icegatheringstatechange",changed);resolve();}
        function changed(){if(peer.iceGatheringState==="complete")done();}
        peer.addEventListener("icegatheringstatechange",changed);
        controller.signal.addEventListener("abort",done,{once:true});
      });
      const endpoint=new URL(encodeURIComponent(id)+"/whip",origin.endsWith("/")?origin:origin+"/");
      if(endpoint.protocol!=="https:")throw Error();
      const timeout=setTimeout(()=>controller.abort(),15000);
      const response=await fetch(endpoint,{method:"POST",headers:{...auth,"Content-Type":"application/sdp"},body:peer.localDescription?.sdp,redirect:"error",signal:controller.signal}).finally(()=>clearTimeout(timeout));
      if(!response.ok)throw Error();
      const location=response.headers.get("Location");
      if(location){
        const url=new URL(location,endpoint);
        if(url.origin===endpoint.origin)resource=url;
      }
      await peer.setRemoteDescription({type:"answer",sdp:await response.text()});
      peer.onconnectionstatechange=()=>{
        connect(peer.connectionState==="connected");
        if(peer.connectionState==="failed"){report("مسیر شبکه WebRTC برقرار نشد.");controller.abort();}
      };
      connect(peer.connectionState==="connected");
      report("در انتظار تأیید دریافت تصویر از سرور");
    }catch{controller.abort();report("ارسال دوربین شروع نشد. تنظیمات WHIP و اتصال شبکه را بررسی کنید.");}
    finally{lock(false);}
  }

  return <section className="panel">
    <h3>دوربین مرورگر</h3>
    <video ref={video} className="aspect-video w-full bg-black" autoPlay muted playsInline aria-label="پیش‌نمایش دوربین"/>
    <div className="row wrap">
      <select aria-label="انتخاب دوربین" value={facing} disabled={!!media||busy} onChange={event=>select(event.target.value)}>
        <option value="user">دوربین جلو</option><option value="environment">دوربین عقب</option>
      </select>
      <button disabled={busy||!!media} onClick={capture}>باز کردن دوربین و میکروفون</button>
      {media&&<><button onClick={()=>{media.getAudioTracks().forEach(track=>{track.enabled=muted;});mute(!muted);}}>{muted?"وصل میکروفون":"قطع میکروفون"}</button>
      <button onClick={()=>{publishing.current?.abort();connect(false);setMedia(undefined);}}>بستن دوربین</button></>}
      {origin&&<button disabled={!active||!media||busy||connected} onClick={publish}>ارسال تصویر به سرور</button>}
    </div>
    {!origin&&<p>پیش‌نمایش محلی فعال است. ارسال دوربین به تنظیم WHIP نیاز دارد.</p>}
    <p role="status">{connected?"اتصال دوربین برقرار است":note}</p>
  </section>;
}
