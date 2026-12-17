"use client";
import { useEffect, useState } from "react";
import { api } from "./api";

type Props = { fields: [string, string, string?][]; submit: string; initial?: any; onSave: (v: any) => Promise<boolean> };
const required = ["name", "price", "number", "email", "password", "restaurant_name"];

export function Form({ fields, submit, initial, onSave }: Props) {
  async function send(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    if ((await onSave(Object.fromEntries(new FormData(form)))) && !initial) form.reset();
  }
  return (
    <form onSubmit={send} className="space-y-2">
      {fields.map(([name, label, type = "text"]) => (
        <label key={name} className={type === "checkbox" ? "flex gap-2" : "block"}>
          {type !== "checkbox" && label}
          {type === "role" ? (
            <select name={name} className="block w-full rounded-md border p-2">
              {["manager", "reception", "kitchen", "waiter"].map((r) => <option key={r}>{r}</option>)}
            </select>
          ) : (
            <input name={name} type={type} defaultValue={initial?.[name]} required={required.includes(name)}
              {...(type === "number" ? { min: 0, step: "0.01" } : {})}
              className={type === "checkbox" ? "!w-auto" : type === "color" ? "h-11" : ""} />
          )}
          {type === "checkbox" && label}
        </label>
      ))}
      <button>{submit}</button>
    </form>
  );
}

export function useAuth() {
  const [auth, setAuth] = useState<any>();
  const [msg, setMsg] = useState("");
  useEffect(() => {
    if (!auth) return;
    const timer = setInterval(() => api("auth/refresh/", { refresh: auth.refresh })
      .then((t) => setAuth((a: any) => ({ ...a, access: t.access }))).catch(() => setAuth(undefined)), 240000);
    return () => clearInterval(timer);
  }, [auth]);
  async function signIn(v: any) {
    try {
      const t = await api("auth/login/", { username: v.email, password: v.password });
      const m = (await api("auth/me/", undefined, t.access)).memberships[0];
      setAuth({ ...t, rid: m.restaurant_id, role: m.role });
      setMsg("");
      return true;
    } catch (e) { setMsg((e as Error).message); return false; }
  }
  return { auth, signIn, msg, setMsg };
}
