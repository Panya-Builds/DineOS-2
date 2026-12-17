"use client";
import { useState } from "react";
import { api } from "../../lib/api";
import { Form } from "../../lib/ui";
export default function Register() {
  const [msg, setMsg] = useState("");
  return (<div className="space-y-3"><h1 className="text-2xl">Register your restaurant</h1>
    <Form submit="Create account" fields={[["restaurant_name", "Restaurant name"], ["email", "Email", "email"], ["password", "Password (8 or more characters)", "password"]]}
      onSave={async (v) => { try { await api("auth/register/", v); window.location.href = "/admin/"; return true; } catch (e) { setMsg((e as Error).message); return false; } }} />
    <p role="alert">{msg}</p></div>);
}
