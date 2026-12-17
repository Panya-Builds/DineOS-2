"use client";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";

export default function Staff() {
  const [auth, setAuth] = useState<any>();
  const [board, setBoard] = useState<any>({ orders: [], requests: [] });
  const [msg, setMsg] = useState("");
  const load = () => api(`restaurants/${auth.rid}/board/`, undefined, auth.access)
    .then((b) => { setBoard(b); setMsg(""); }).catch((e) => setMsg(e.message));

  useEffect(() => {
    if (!auth) return;
    load();
    const poll = setInterval(load, 4000);
    return () => clearInterval(poll);
  }, [auth]);
  useEffect(() => {
    if (!auth) return;
    const renew = setInterval(() => api("auth/refresh/", { refresh: auth.refresh })
      .then((t) => setAuth({ ...auth, access: t.access })).catch(() => setAuth(undefined)), 240000);
    return () => clearInterval(renew);
  }, [auth]);

  async function login(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    try {
      const t = await api("auth/login/", { username: f.get("email"), password: f.get("password") });
      const me = await api("auth/me/", undefined, t.access);
      setAuth({ ...t, rid: me.memberships[0].restaurant_id });
    } catch (err) { setMsg((err as Error).message); }
  }
  const post = (path: string, body: object) =>
    api(`restaurants/${auth.rid}/${path}`, body, auth.access).then(load).catch((e) => setMsg(e.message));
  function move(id: number, status: string) {
    const needs = status === "rejected" || status === "cancelled";
    const reason = needs ? window.prompt("Reason") : "";
    if (needs && !reason) return;
    post(`orders/${id}/`, { status, reason });
  }

  if (!auth) return (
    <form onSubmit={login} className="space-y-3">
      <h1 className="text-2xl">Staff sign in</h1>
      <input name="email" type="email" placeholder="Email" required />
      <input name="password" type="password" placeholder="Password" required />
      <button>Sign in</button><p role="alert">{msg}</p>
    </form>
  );
  return (
    <div className="space-y-4">
      <p role="alert">{msg}</p>
      {board.requests.map((r: any) => (
        <p key={r.id} className="flex justify-between bg-amber-100 p-3">
          Table {r.table__number}: {r.kind === "bill" ? "bill" : "waiter"}
          <button onClick={() => post(`requests/${r.id}/`, { done: true })}>Done</button>
        </p>
      ))}
      <h1 className="text-2xl">Open orders</h1>
      {!board.orders.length && <p>No open orders. New ones appear here.</p>}
      {board.orders.map((o: any) => (
        <section key={o.id} className="border-t-4 border-teal-700 py-2">
          <h2 className="text-lg">Table {o.table}, order {o.number}: {o.status}</h2>
          <p className="text-sm">{Math.floor((Date.now() - Date.parse(o.created_at)) / 60000)} min ago</p>
          {o.items.map((i: any, n: number) => <p key={n}>{i.quantity} × {i.name} {i.note && <em>({i.note})</em>}</p>)}
          <div className="mt-2 flex gap-2">{o.actions.map((a: string) => <button key={a} onClick={() => move(o.id, a)}>Mark {a}</button>)}</div>
        </section>
      ))}
    </div>
  );
}
