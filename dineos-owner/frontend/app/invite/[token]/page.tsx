"use client";
import { useParams } from "next/navigation";
import { useState } from "react";
import { api } from "../../../lib/api";
import { Form } from "../../../lib/ui";

export default function Invite() {
  const { token } = useParams<{ token: string }>();
  const [msg, setMsg] = useState("");
  const [done, setDone] = useState(false);
  if (done) return <p>Your account is ready. <a className="underline" href="/staff/">Sign in as staff</a> or, if you are a manager, <a className="underline" href="/admin/">as manager</a>.</p>;
  return (
    <div className="space-y-3">
      <h1 className="text-2xl">Join your restaurant team</h1>
      <p>Choose a password. If you already have a DineOS account, enter its password.</p>
      <Form submit="Create my account" fields={[["password", "Password", "password"]]}
        onSave={async (v) => {
          try { await api("auth/accept-invite/", { ...v, token }); setDone(true); return true; }
          catch (e) { setMsg((e as Error).message); return false; }
        }} />
      <p role="alert">{msg}</p>
    </div>
  );
}
