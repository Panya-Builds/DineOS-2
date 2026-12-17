export async function api(path: string, body?: unknown, token?: string, method?: string) {
  const res = await fetch(`/api/${path}`, {
    method: method ?? (body ? "POST" : "GET"),
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const d = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error((d.detail ?? Object.values(d).flat()[0]) ?? "That did not work. Please try again.");
  return d;
}
// crypto.randomUUID needs HTTPS; this also works on a phone over local Wi-Fi.
export const uuid = () => "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) =>
  (+c ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (+c / 4)))).toString(16));
