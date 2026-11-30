"use client";

import { useEffect, useId, useState } from "react";

export interface Option { value: string; label: string; image?: string; detail?: string }

export function EntityCombobox({ label, selected, onChange, load }: {
  label: string; selected: Option | null; onChange: (value: Option | null) => void;
  load: (query: string, page: number) => Promise<{ options: Option[]; more: boolean }>;
}) {
  const id = useId();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [index, setIndex] = useState(-1);
  const [data, setData] = useState<{ options: Option[]; more: boolean }>();
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  useEffect(() => {
    if (!open) return;
    let current = true;
    const timer = setTimeout(() => {
      setState("loading");
      load(query, page).then(result => {
        if (current) { setData(result); setIndex(-1); setState("ready"); }
      }, () => { if (current) setState("error"); });
    }, 250);
    return () => { current = false; clearTimeout(timer); };
  }, [open, query, page, load]);
  function pick(option: Option | null) {
    onChange(option); setOpen(false); setQuery(""); setPage(1);
  }
  return <div className="grid gap-2">
    <label htmlFor={id}>{label}</label>
    <input className="control" id={id} role="combobox" aria-autocomplete="list" aria-controls={id + "-options"} aria-expanded={open}
      aria-activedescendant={index < 0 ? undefined : id + "-" + index}
      placeholder="نام گزینه را جست‌وجو کنید" value={open ? query : selected?.label ?? ""}
      onFocus={() => setOpen(true)} onChange={event => { setOpen(true); setPage(1); setQuery(event.target.value); }}
      onKeyDown={event => {
        if (event.key === "Escape") { setOpen(false); return; }
        if (event.key === "Tab") { setOpen(false); return; }
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault(); setOpen(true);
          setIndex(current => Math.max(0, Math.min((data?.options.length ?? 1) - 1, current + (event.key === "ArrowDown" ? 1 : -1))));
        }
        if (open && event.key === "Enter") {
          event.preventDefault();
          const option = data?.options[index];
          if (option && state === "ready") pick(option);
        }
      }} />
    {selected && <button type="button" className="action justify-self-start" onClick={() => pick(null)}>پاک‌کردن انتخاب</button>}
    {open && <div className="panel grid gap-1">
      {state === "loading" && <p role="status">در حال بارگیری…</p>}
      {state === "error" && <p role="alert">دریافت گزینه‌ها انجام نشد. دوباره جست‌وجو کنید.</p>}
      <div id={id + "-options"} role="listbox" aria-label={label} className="max-h-56 overflow-auto">
        {state === "ready" && data?.options.map((option, position) =>
          <button key={option.value} id={id + "-" + position} role="option" aria-selected={position === index}
            type="button" tabIndex={-1} className="action my-1 flex w-full items-center gap-2 text-start"
            onPointerDown={event => event.preventDefault()} onClick={() => pick(option)}>
            {option.image && <img src={option.image} alt="" className="size-8 rounded object-cover" />}<span>{option.label}{option.detail && <small className="block text-white/70">{option.detail}</small>}</span>
          </button>)}
      </div>
      {state === "ready" && !data?.options.length && <p>گزینه‌ای پیدا نشد.</p>}
      {state === "ready" && (page > 1 || data?.more) && <div className="flex gap-2">
        <button type="button" className="action" disabled={page === 1} onClick={() => setPage(page - 1)}>قبلی</button>
        <button type="button" className="action" disabled={!data?.more} onClick={() => setPage(page + 1)}>بعدی</button>
      </div>}
    </div>}
  </div>;
}
