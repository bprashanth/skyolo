import { CONFIG } from "./config";

async function req(path: string, opts: RequestInit = {}) {
  const r = await fetch(`${CONFIG.API_BASE}${path}`, {
    ...opts,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(opts.headers || {}),
    },
  });
  if (!r.ok) {
    const txt = await r.text();
    throw new Error(txt || `HTTP ${r.status}`);
  }
  return r;
}

export const api = {
  async login(password: string) {
    await req("/login", { method: "POST", body: JSON.stringify({ password }) });
  },
  async me() {
    await req("/me");
  },
  async feed(): Promise<{ items: any[] }> {
    const r = await req("/feed");
    return r.json();
  },
  async paper(id: string) {
    const r = await req(`/paper/${id}`);
    return r.json();
  },
  async paperContent(id: string) {
    const r = await req(`/paper/${id}/content`);
    return r.json();
  },
  async paperSummary(id: string) {
    const r = await req(`/paper/${id}/summary`, { method: "POST" });
    return r.json();
  },
  async realtimeCall(offerSdp: string): Promise<string> {
    const r = await fetch(`${CONFIG.API_BASE}/realtime/call`, {
      method: "POST",
      body: offerSdp,
      headers: { "Content-Type": "application/sdp" },
      credentials: "include",
    });
    if (!r.ok) throw new Error(await r.text());
    return r.text();
  },
  async debugSdp(offerSdp: string) {
    const r = await fetch(`${CONFIG.API_BASE}/debug/sdp`, {
      method: "POST",
      body: offerSdp,
      headers: { "Content-Type": "application/sdp" },
      credentials: "include",
    });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
};

