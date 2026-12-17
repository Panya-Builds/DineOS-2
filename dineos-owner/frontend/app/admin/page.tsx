"use client";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { Form, useAuth } from "../../lib/ui";

const S = ({ t, children }: { t: string; children: React.ReactNode }) => <section className="space-y-3 border-t-2 border-teal-800 pt-3"><h2 className="text-xl font-semibold">{t}</h2>{children}</section>;
const Row = ({ label, children }: { label: string; children?: React.ReactNode }) => <div className="flex flex-wrap items-center gap-2"><span className="flex-1">{label}</span>{children}</div>;

export default function Admin() {
  const { auth, signIn, msg, setMsg } = useAuth();
  const [d, setD] = useState<any>();
  const [link, setLink] = useState("");
  const owner = auth?.role === "owner", manages = owner || auth?.role === "manager";
  const call = (path: string, body?: object, method?: string) => api(`restaurants/${auth.rid}/${path}`, body, auth.access, method);
  async function load() {
    const [r, cats, items, tables, setup, staff] = await Promise.all([call(""), call("categories/"), call("items/"), call("tables/"), call("onboarding/"), owner ? call("staff/") : []]);
    setD({ r, cats, items, tables, setup, staff });
  }
  useEffect(() => { if (manages) load().catch((e) => setMsg(e.message)); }, [auth?.rid]);
  async function run(p: Promise<unknown>) {
    try { await p; setMsg("Saved."); await load(); return true; } catch (e) { setMsg((e as Error).message); return false; }
  }
  const remove = (path: string, what: string) => window.confirm(`Delete ${what}?`) && run(call(path, undefined, "DELETE"));
  async function download(t: any) {
    const res = await fetch(`/api/restaurants/${auth.rid}/tables/${t.id}/qr/`, { headers: { Authorization: `Bearer ${auth.access}` } });
    if (!res.ok) return setMsg("Could not create the QR code. Try again.");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await res.blob()); a.download = `table-${t.number}.svg`; a.click();
  }
  if (!auth) return (<div className="space-y-3"><h1 className="text-2xl">Owner and manager sign in</h1>
    <Form fields={[["email", "Email", "email"], ["password", "Password", "password"]]} submit="Sign in" onSave={signIn} />
    <p role="alert">{msg}</p><a className="underline" href="/register/">Register your restaurant</a></div>);
  if (!manages) return <p>This page is for owners and managers. <a className="underline" href="/staff/">Open the staff screen</a></p>;
  if (!d) return <p>{msg || "Loading…"}</p>;
  return (<div className="space-y-8 pb-16">
    <h1 className="font-serif text-3xl">{d.r.name}</h1>
    <p role="status" className="sticky top-0 bg-white">{msg}</p>
    <S t="Setup"><ul>{Object.entries(d.setup.steps).map(([k, ok]) => <li key={k}>{ok ? "Done" : "To do"}: {k}</li>)}</ul></S>
    {owner && <S t="Profile and branding"><Form initial={d.r} submit="Save profile" onSave={(v) => run(call("", v, "PATCH"))}
      fields={[["name", "Restaurant name"], ["address", "Address"], ["phone", "Phone"], ["welcome_message", "Welcome message"], ["theme_color", "Theme colour", "color"], ["logo", "Logo image link", "url"]]} /></S>}
    <S t="Menu">
      {d.cats.map((c: any) => (<div key={c.id} className="space-y-2">
        <Row label={c.name}><button onClick={() => remove(`categories/${c.id}/`, c.name)}>Delete category</button></Row>
        {d.items.filter((i: any) => i.category === c.id).map((i: any) => (<Row key={i.id} label={`${i.name}, ${d.r.currency} ${i.price}`}>
          <button onClick={() => { const price = window.prompt("New price", i.price); if (price) run(call(`items/${i.id}/`, { price }, "PATCH")); }}>Edit price</button>
          <button onClick={() => run(call(`items/${i.id}/`, { is_available: !i.is_available }, "PATCH"))}>{i.is_available ? "Mark sold out" : "Mark available"}</button>
          <button onClick={() => remove(`items/${i.id}/`, i.name)}>Delete</button></Row>))}
        <details><summary>Add dish to {c.name}</summary>
          <Form submit="Add dish" onSave={(v) => run(call("items/", { ...v, category: c.id, is_veg: v.is_veg === "on" }))}
            fields={[["name", "Dish name"], ["price", "Price", "number"], ["description", "Description"], ["image", "Image link", "url"], ["is_veg", "Vegetarian", "checkbox"]]} />
        </details></div>))}
      <Form submit="Add category" fields={[["name", "New category"]]} onSave={(v) => run(call("categories/", v))} />
    </S>
    <S t="Tables">
      {d.tables.map((t: any) => (<Row key={t.id} label={`Table ${t.number}`}>
        <button onClick={() => download(t)}>Download QR</button>
        <button onClick={() => window.confirm("The printed code will stop working. Reset it?") && run(call(`tables/${t.id}/rotate/`, {}))}>Reset QR</button>
        <button onClick={() => remove(`tables/${t.id}/`, `table ${t.number}`)}>Delete</button></Row>))}
      <Form submit="Add table" fields={[["number", "Table number"]]} onSave={(v) => run(call("tables/", v))} />
    </S>
    {owner && <S t="Staff">
      {d.staff.map((s: any) => <Row key={s.id} label={`${s.email}, ${s.role}`}>{s.role !== "owner" && <button onClick={() => remove(`staff/${s.id}/`, s.email)}>Remove</button>}</Row>)}
      <Form submit="Create invite link" fields={[["email", "Staff email", "email"], ["role", "Role", "role"]]} onSave={(v) => run(call("invites/", v).then((x) => setLink(x.invite_url)))} />
      {link && <p className="break-all">Send this link to them (works once, for 3 days): {link}</p>}
    </S>}
  </div>);
}
