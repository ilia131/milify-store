"use client";
import {useRouter} from "next/navigation";
import {destination,useSession} from "./session";
import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/client";
export function AuthForm({
  mode,
  enabled, next,
}: {
  mode: "login" | "register" | "forgot-password";
  enabled: boolean;
  next?: string;
}) {
  const router=useRouter();
  const {sync}=useSession();
  const [note, set] = useState(""),
    [busy, lock] = useState(false);
  const register = mode === "register",
    reset = mode === "forgot-password";
  const fields = [
    ...(register
      ? [
          ["first_name", "نام"],
          ["last_name", "نام خانوادگی"],
          ["username", "نام کاربری"],
        ]
      : []),
    ["email", "ایمیل"],
    ...(!reset ? [["password", "رمز عبور"]] : []),
    ...(register ? [["re_password", "تکرار رمز عبور"]] : []),
  ];
  return (
    <section className="panel auth">
      <h1>
        {register
          ? "ساخت حساب میلی‌فای"
          : reset
            ? "بازیابی رمز عبور"
            : "ورود به میلی‌فای"}
      </h1>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const data = Object.fromEntries(new FormData(e.currentTarget));
          if (register && data.password !== data.re_password) {
            set("تکرار رمز عبور یکسان نیست");
            return;
          }
          lock(true);
          try {
            await api(
              register
                ? "users/"
                : reset
                  ? "users/reset_password/"
                  : "live/login/",
              "POST",
              data,
            );
            if(!register&&!reset){
              const user=await sync(false);
              if(!user)throw Error("نشست ورود ایجاد نشد.");
              router.replace(destination(user,next));
              return;
            }
            set(
              reset
                ? "درخواست بازیابی ارسال شد"
                : register
                  ? "حساب ایجاد شد"
                  : "وارد حساب شدید",
            );
          } catch (e) {
            set((e as Error).message);
          } finally {
            lock(false);
          }
        }}
      >
        {fields.map(([key, label]) => (
          <label key={key}>
            {label}
            <input
              required
              name={key}
              type={
                key.includes("password")
                  ? "password"
                  : key === "email"
                    ? "email"
                    : "text"
              }
              maxLength={key.includes("password") ? 128 : 254}
              autoComplete={
                key === "password" && !register
                  ? "current-password"
                  : key.includes("password")
                    ? "new-password"
                    : key === "email"
                      ? "email"
                      : undefined
              }
            />
          </label>
        ))}
        <button className="primary" disabled={busy || !enabled}>
          {reset ? "ارسال لینک بازیابی" : register ? "ثبت‌نام" : "ورود"}
        </button>
      </form>
      <p role="status">
        {note || (!enabled ? "احراز هویت در محیط پیش‌نمایش غیرفعال است." : "")}
      </p>
      <div className="row wrap">
        <Link href="/login">ورود</Link>
        <Link href="/register">ثبت‌نام</Link>
        <Link href="/forgot-password">فراموشی رمز</Link>
      </div>
    </section>
  );
}
