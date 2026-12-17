"use client";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, uuid } from "../../../lib/api";

export default function Menu() {
  const { token } = useParams<{ token: string }>();
  const base = `public/tables/${token}/`;
  const [menu, setMenu] = useState<any>();
  const [cart, setCart] = useState<Record<number, number>>({});
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [find, setFind] = useState("");
  const [veg, setVeg] = useState(false);
  const [key, setKey] = useState("");
  const [order, setOrder] = useState<any>();
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef("");
  const fail = (e: Error) => setMsg(e.message);

  useEffect(() => {
    api(base).then(setMenu).catch(fail);
    try { setKey(localStorage.getItem(token) ?? ""); } catch {}
  }, [token]);
  useEffect(() => {
    if (!key) return;
    const load = () => api(`${base}orders/${key}/`).then(setOrder).catch(() => {});
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [key]);

  if (!menu) return <p>{msg || "Opening the menu…"}</p>;
  const money = (n: number) => new Intl.NumberFormat("en-IN", { style: "currency", currency: menu.currency }).format(n);
  const total = menu.items.reduce((sum: number, i: any) => sum + (cart[i.id] ?? 0) * Number(i.price), 0);
  const add = (id: number, n: number) => {
    pending.current = "";
    setCart((c) => ({ ...c, [id]: Math.min(50, Math.max(0, (c[id] ?? 0) + n)) }));
  };
  async function place() {
    setBusy(true);
    pending.current ||= uuid();  // same key on retry, so no duplicate order
    const lines = Object.entries(cart).filter(([, q]) => q).map(([id, q]) => ({ item: +id, quantity: q, note: notes[+id] ?? "" }));
    try {
      setOrder(await api(`${base}orders/`, { key: pending.current, lines }));
      setKey(pending.current);
      try { localStorage.setItem(token, pending.current); } catch {}
      pending.current = ""; setCart({}); setNotes({}); setMsg("Order sent.");
    } catch (e) { fail(e as Error); }
    setBusy(false);
  }
  const ask = (kind: string) => api(`${base}requests/`, { kind })
    .then(() => setMsg(kind === "bill" ? "Bill requested." : "A waiter has been called.")).catch(fail);

  return (
    <div className="space-y-4 pb-28">
      <header className="border-t-8 pt-3" style={{ borderColor: menu.theme_color }}>
        {menu.logo && <img src={menu.logo} alt="" className="h-14" />}
        <h1 className="font-serif text-3xl">{menu.restaurant}</h1>
        <p>Table {menu.table}. {menu.welcome_message}</p>
      </header>
      <div className="flex gap-2">
        <button onClick={() => ask("call")}>Call waiter</button>
        <button onClick={() => ask("bill")}>Request bill</button>
      </div>
      <p role="status">{msg}</p>
      {order && <p className="border-l-4 pl-3" style={{ borderColor: menu.theme_color }}>Order {order.number}: {order.status}. {money(+order.total)} {order.reason}</p>}
      <input aria-label="Search dishes" placeholder="Search dishes" value={find} onChange={(e) => setFind(e.target.value)} />
      <label className="flex gap-2"><input type="checkbox" className="!w-auto" checked={veg} onChange={(e) => setVeg(e.target.checked)} />Vegetarian only</label>
      <ul className="divide-y divide-stone-200">
        {menu.items.filter((i: any) => (!veg || i.is_veg) && i.name.toLowerCase().includes(find.toLowerCase())).map((i: any) => (
          <li key={i.id} className="py-3">
            <div className="flex items-center justify-between gap-3">
              <div>
                {i.image && <img src={i.image} alt={i.name} className="mb-2 h-32 rounded-md object-cover" />}
                <h2 className="text-lg">{i.name}</h2>
                <p className="text-sm">{money(+i.price)}, {i.is_veg ? "vegetarian" : "non-vegetarian"}. {i.description}</p>
              </div>
              <div className="flex items-center gap-2">
                {!!cart[i.id] && <><button aria-label={`Remove ${i.name}`} onClick={() => add(i.id, -1)}>−</button>{cart[i.id]}</>}
                <button aria-label={`Add ${i.name}`} onClick={() => add(i.id, 1)}>+</button>
              </div>
            </div>
            {!!cart[i.id] && <input aria-label="Special instructions" placeholder="Special instructions" maxLength={200} value={notes[i.id] ?? ""} onChange={(e) => { pending.current = ""; setNotes({ ...notes, [i.id]: e.target.value }); }} />}
          </li>
        ))}
      </ul>
      {total > 0 && <div className="fixed inset-x-0 bottom-0 bg-white p-4 shadow-lg">
        <button disabled={busy} onClick={place} className="mx-auto block w-full max-w-xl text-white" style={{ background: menu.theme_color }}>Place order, {money(total)}</button>
      </div>}
    </div>
  );
}
