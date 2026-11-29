"use client";
import { useId, useRef, useState, type FormEvent, type InputHTMLAttributes } from "react";
import { control, errorText } from "./ui";

export type Fields = Record<string, string>;
export type Rule = { required?: boolean; max: number; test?: (value: string) => boolean; invalid?: string };
export type Rules = Record<string, Rule>;

export const digits = (value: string) => value.replace(/[۰-۹٠-٩]/g, digit => String(digit.charCodeAt(0) - (digit >= "۰" ? "۰" : "٠").charCodeAt(0)));
const email: Rule = {required:true,max:255,test:value=>/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value),invalid:"ایمیل معتبر وارد کنید."};
const password: Rule = {required:true,max:128};
const newPassword: Rule = {...password,test:value=>value.length>=8&&!/^\d+$/.test(digits(value)),invalid:"رمز باید حداقل ۸ نویسه داشته باشد و فقط عدد نباشد."};
export const loginRules:Rules = {email,password};
export const signupRules:Rules = {email,password:newPassword,re_password:password,
  username:{required:true,max:120},first_name:{required:true,max:120},last_name:{required:true,max:120}};
export const passwordRules:Rules = {current_password:password,new_password:newPassword,confirm_password:password};
export const mobile = (value: string) => digits(value).replace(/[ ()-]/g,"");

export function validate(values:Fields,rules:Rules) {
  const errors:Fields={};
  for(const [name,rule] of Object.entries(rules)){
    const value=values[name]??"";
    if(!value.trim()&&rule.required) errors[name]="این فیلد الزامی است.";
    else if(value.length>rule.max) errors[name]=`حداکثر ${rule.max.toLocaleString("fa-IR")} نویسه وارد کنید.`;
    else if(value&&rule.test&&!rule.test(value)) errors[name]=rule.invalid??"مقدار واردشده معتبر نیست.";
  }
  if(values.re_password&&values.password!==values.re_password) errors.re_password="تکرار رمز با رمز عبور مطابقت ندارد.";
  if(values.confirm_password&&values.new_password!==values.confirm_password) errors.confirm_password="تکرار رمز با رمز جدید مطابقت ندارد.";
  return errors;
}

function serverErrors(error:unknown,rules:Rules) {
  const payload=(error as {data?:Record<string,unknown>})?.data;
  const details=payload?.details??payload;
  const errors:Fields={};
  if(details&&typeof details==="object") for(const [name,value] of Object.entries(details)){
    if(!Object.hasOwn(rules,name)) continue;
    const message=Array.isArray(value)?value[0]:value;
    if(typeof message!=="string") continue;
    errors[name]=/[\u0600-\u06ff]/.test(message)?message:
      /already|exists|unique/i.test(message)?"این مقدار قبلاً ثبت شده است.":
      /too common|similar/i.test(message)?"یک رمز متفاوت و قوی‌تر انتخاب کنید.":
      /required|blank/i.test(message)?"این فیلد الزامی است.":"مقدار واردشده را بررسی کنید.";
  }
  return errors;
}

export function useValidatedForm() {
  const [errors,setErrors]=useState<Fields>({});
  const lock=useRef(false);
  const clear=()=>setErrors({});
  function onChange(event:FormEvent<HTMLFormElement>) {
    const name=(event.target as HTMLInputElement).name;
    if(errors[name]) setErrors(current=>({...current,[name]:""}));
  }
  async function submit(event:FormEvent<HTMLFormElement>,rules:Rules,onSubmit:(values:Fields)=>Promise<void>,onError:(message:string)=>void){
    event.preventDefault();
    if(lock.current) return;
    const form=event.currentTarget;
    const values=Object.fromEntries(Array.from(new FormData(form),([name,value])=>[
      name,/password/.test(name)?String(value):String(value).trim(),
    ]));
    const invalid=validate(values,rules);
    setErrors(invalid);
    if(Object.keys(invalid).length) {
      (form.elements.namedItem(Object.keys(invalid)[0]) as HTMLElement|null)?.focus();
      return;
    }
    lock.current=true;
    try { await onSubmit(values); }
    catch(error) {
      const fields=serverErrors(error,rules);
      setErrors(fields);
      const first=Object.keys(fields)[0];
      if(first) (form.elements.namedItem(first) as HTMLElement|null)?.focus();
      else onError(errorText(error));
    } finally { lock.current=false; }
  }
  return {errors,clear,onChange,submit};
}

export function FormInput({label,error,className,...props}:InputHTMLAttributes<HTMLInputElement>&{label:string;error?:string}) {
  const id=useId();
  return <div className="min-w-0">
    <label className="mb-1 block text-sm font-semibold" htmlFor={id}>{label}{props.required&&<span aria-hidden className="ms-1 text-red-700">*</span>}</label>
    <input {...props} id={id} className={control+" "+(className??"")} aria-invalid={!!error} aria-describedby={error?id+"-error":undefined}/>
    {error&&<p id={id+"-error"} className="mt-1 text-sm text-red-800" role="alert">{error}</p>}
  </div>;
}
