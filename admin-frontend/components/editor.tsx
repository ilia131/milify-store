"use client";
import {useRef,useState} from "react";
import {useForm,useWatch} from "react-hook-form";
import {z} from "zod";
import {AdminError,api,type RecordData} from "../lib/api";
import EntityField from "./EntityField";
import type {Field} from "../lib/resources";

export function Editor({path,row,fields,onSaved,prefill={}}:{
  path:string;row?:RecordData;fields:Field[];onSaved:()=>void;prefill?:RecordData;
}) {
  const shown = fields.filter(field=>!row||!field.createOnly);
  const [error,setError] = useState("");
  const busy=useRef(false);
  const form = useForm<RecordData>({defaultValues:Object.fromEntries(shown.map(field=>{
    const raw=row?.[field.key]??prefill[field.key];
    return [field.key,field.kind==="file"?undefined:field.kind==="json"?JSON.stringify(raw??{}):raw??(field.kind==="checkbox"?false:"")];
  }))});
  const current = useWatch({control:form.control});
  const submit = form.handleSubmit(async values=>{
    if(busy.current)return;
    busy.current=true;
    setError("");
    const data:RecordData = {};
    let valid = true;
    try {
      for(const field of shown) {
        const raw = values[field.key];
        const input = field.kind==="file" ? (raw as FileList|undefined)?.item(0) : raw;
        if(input===null||input===undefined||input==="") {
          if(field.required && !(row&&field.kind==="file")) {
            form.setError(field.key,{message:"این فیلد الزامی است."});valid=false;
          } else if(field.kind!=="file"&&field.kind!=="number"&&field.kind!=="datetime-local") data[field.key]="";
          continue;
        }
        try {
          if(field.kind==="json") data[field.key]=z.record(z.string(),z.unknown()).parse(JSON.parse(String(input)));
          else if(field.kind==="email") data[field.key]=z.email().parse(input);
          else if(field.kind==="number") data[field.key]=z.number().parse(Number(input));
          else if(field.kind==="datetime-local") data[field.key]=new Date(String(input)).toISOString();
          else if(input instanceof File) data[field.key]=z.file().max(8*1024*1024).parse(input);
          else data[field.key]=input;
        } catch {
          form.setError(field.key,{message:"مقدار یا قالب این فیلد معتبر نیست."});valid=false;
        }
      }
      if(!valid)return;
      const multipart = Object.values(data).some(value=>value instanceof File);
      const payload = multipart ? new FormData() : data;
      if(payload instanceof FormData) for(const [key,value] of Object.entries(data)) {
        payload.append(key,value instanceof File?value:typeof value==="object"?JSON.stringify(value):String(value));
      }
      await api(path,row?"PATCH":"POST",payload);
      onSaved();
    } catch (cause) {
      if(cause instanceof AdminError) {
        for(const field of shown) if(cause.fields[field.key]) form.setError(field.key,{message:"مقدار را بررسی کنید."});
      }
      setError(cause instanceof Error?cause.message:"عملیات انجام نشد.");
    } finally {busy.current=false;}
  });
  return <form className="grid gap-4 md:grid-cols-2" noValidate onSubmit={submit}>
    {shown.map(field=>{
      const props=form.register(field.key);
      const invalid=form.formState.errors[field.key];
      if(field.kind==="entity") {
        const kind=field.entity==="dynamic"?{STORE_PRODUCT:"products",STORE_CATEGORY:"categories",STORE_ARTIST:"stores"}[String(current.page_type) as "STORE_PRODUCT"|"STORE_CATEGORY"|"STORE_ARTIST"]:field.entity;
        return <div key={field.key}>{kind?<EntityField kind={kind} label={field.label} purpose={field.purpose} value={current[field.key]}
          onChange={value=>form.setValue(field.key,value,{shouldValidate:true})}/>:<p>ابتدا نوع صفحه را انتخاب کنید.</p>}
          {invalid&&<p role="alert">{String(invalid.message)}</p>}</div>;
      }
      if(field.kind==="choice")return <label key={field.key}>{field.label}<select {...props} className="control" onChange={event=>{
        void props.onChange(event);if(field.key==="page_type")form.setValue("object_id","");
      }}><option value="">انتخاب کنید</option>{Object.entries(field.options??{}).map(([value,label])=>
        <option key={value} value={value}>{label}</option>)}</select></label>;
      return <label key={field.key} className={field.kind==="textarea"?"md:col-span-2":""}>
        <span className="mb-1 block text-sm">{field.label}</span>
        {field.kind==="textarea"||field.kind==="json"?
          <textarea {...props} rows={3} className="control" aria-invalid={!!invalid} dir={field.kind==="json"?"ltr":undefined}/>:
          <input {...props} type={field.kind??"text"} aria-invalid={!!invalid} step={field.kind==="number"?"any":undefined}
            accept={field.kind==="file"?"image/jpeg,image/png,image/webp":undefined}
            className={field.kind==="checkbox"?"size-5 accent-green-500":"control"}/>}
        {invalid&&<span role="alert" className="danger mt-1 block text-xs">{String(invalid.message)}</span>}
      </label>;
    })}
    {error&&<p className="danger md:col-span-2" role="alert">{error}</p>}
    <button className="action primary w-fit" disabled={form.formState.isSubmitting}>ذخیره</button>
  </form>;
}
