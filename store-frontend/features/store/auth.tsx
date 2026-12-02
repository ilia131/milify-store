"use client";

import Image from "next/image";
import Link from "next/link";
import {redirect, useRouter} from "next/navigation";
import {ArrowRight, PackageCheck, ShoppingBag, UserRound} from "lucide-react";
import {useState} from "react";
import {FormInput, loginRules, signupRules, useValidatedForm} from "./forms";
import {useLoginMutation, useProfileQuery, useRegisterMutation} from "./session";
import {primary} from "./ui";

export function AuthPage({registerMode = false, registered = false}: {
  registerMode?: boolean;
  registered?: boolean;
}) {
  const profile = useProfileQuery();
  const router = useRouter();
  const [login, logging] = useLoginMutation();
  const [register, registering] = useRegisterMutation();
  const [message, setMessage] = useState("");
  const form = useValidatedForm();
  const busy = logging.isLoading || registering.isLoading;

  if (profile.data) redirect("/account/");

  return <div className="store-auth">
    <aside className="store-auth-aside">
      <Link href="/" className="store-brand"><Image src="/Icons/milify-192.png" width={48} height={48} alt=""/> میلی‌فای استور</Link>
      <p className="store-auth-aside-title">محصولات هنرمندان، در فروشگاه میلی‌فای</p>
      <ul>
        <li><ShoppingBag size={21} aria-hidden/> خرید محصولات اختصاصی هنرمندان</li>
        <li><PackageCheck size={21} aria-hidden/> مشاهده و پیگیری سفارش‌ها</li>
        <li><UserRound size={21} aria-hidden/> مدیریت حساب و آدرس‌های تحویل</li>
      </ul>
    </aside>
    <section className="store-auth-content" aria-labelledby="store-auth-title">
      <Link href="/" className="store-auth-back"><ArrowRight size={17} aria-hidden/> بازگشت به فروشگاه</Link>
      <h1 id="store-auth-title" className="store-page-title">{registerMode ? "ساخت حساب کاربری" : "ورود به حساب کاربری"}</h1>
      {registered && <p className="store-auth-success" role="status">حساب ایجاد شد. اکنون وارد شوید.</p>}
      <form className="store-auth-form" noValidate onChange={form.onChange} aria-busy={busy}
        onSubmit={event => {
          setMessage("");
          void form.submit(event, registerMode ? signupRules : loginRules, async values => {
            if (registerMode) {
              await register(values).unwrap();
              router.replace("/account/login/?registered=1");
            } else {
              await login({email:values.email,password:values.password}).unwrap();
            }
          }, setMessage);
        }}>
        {registerMode && <div className="store-auth-names">
          <FormInput label="نام" name="first_name" autoComplete="given-name" maxLength={120} error={form.errors.first_name} required/>
          <FormInput label="نام خانوادگی" name="last_name" autoComplete="family-name" maxLength={120} error={form.errors.last_name} required/>
        </div>}
        {registerMode && <FormInput label="نام کاربری" name="username" autoComplete="username" maxLength={120} error={form.errors.username} required/>}
        <FormInput label="ایمیل" name="email" dir="ltr" type="email" autoComplete="email" maxLength={255} error={form.errors.email} required/>
        <FormInput label="رمز عبور" name="password" type="password" autoComplete={registerMode?"new-password":"current-password"} maxLength={128} error={form.errors.password} required/>
        {registerMode && <FormInput label="تکرار رمز عبور" name="re_password" type="password" autoComplete="new-password" maxLength={128} error={form.errors.re_password} required/>}
        <button className={primary} disabled={busy}>{busy ? "در حال ارسال…" : registerMode ? "ایجاد حساب" : "ورود"}</button>
        {message && <p role="alert" className="text-sm text-red-800">{message}</p>}
      </form>
      <p className="store-auth-switch">
        {registerMode ? "قبلاً ثبت‌نام کرده‌اید؟" : "حساب کاربری ندارید؟"}{" "}
        <Link href={registerMode?"/account/login/":"/account/register/"}>{registerMode?"ورود":"ثبت‌نام"}</Link>
      </p>
    </section>
  </div>;
}
