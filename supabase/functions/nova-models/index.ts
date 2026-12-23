// Nova models proxy — Supabase Edge Function (Deno)
// Fetches a provider's /models list SERVER-SIDE so the phone browser
// never hits CORS errors (Groq/Gemini/OpenRouter all allow browser calls
// in theory, but ad-blockers, corporate nets and iOS quirks break them).
// The user's own API key is forwarded only to the provider they chose,
// over HTTPS, and is never stored or logged.
//
// POST /functions/v1/nova-models
// Body: { "provider": "groq|gemini|openrouter|openai|custom", "apiKey": "...", "baseUrl": "https://..." }
// (baseUrl required for custom; ignored otherwise except gemini variant)
// Response: { ok:true, provider, count, models:[ids...] }  (already filtered to chat models)

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, apikey",
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...corsHeaders },
  });
}

const DEFAULT_BASE: Record<string, string> = {
  groq: "https://api.groq.com/openai/v1",
  gemini: "https://generativelanguage.googleapis.com/v1beta/openai/",
  openrouter: "https://openrouter.ai/api/v1",
  openai: "https://api.openai.com/v1",
};

function clean(ids: string[], prov: string): string[] {
  const skip = /(embed|whisper|tts|audio|image|dall|moderation|realtime|vision|base$|-base|prompt-guard|orpheus|safeguard)/i;
  let out = [...new Set(ids.filter(Boolean))].filter((i) => !skip.test(i));
  if (prov === "groq") out = out.filter((i) => /(llama|mixtral|gemma|deepseek|qwen|llava|moonshot|kimi|gpt-oss|allam)/i.test(i));
  if (prov === "openai") out = out.filter((i) => /^gpt-|^o[0-9]/.test(i));
  if (prov === "gemini") out = out.filter((i) => /gemini/i.test(i));
  return out.sort((a, b) => a.localeCompare(b));
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: corsHeaders });
  if (req.method !== "POST") return json({ ok: false, error: "POST only" }, 405);

  let payload: any;
  try { payload = await req.json(); } catch { return json({ ok: false, error: "Invalid JSON" }, 400); }
  const prov: string = payload?.provider || "groq";
  const apiKey: string = payload?.apiKey || "";
  const base: string = String(payload?.baseUrl || DEFAULT_BASE[prov] || "").replace(/\/+$/, "");
  if (!apiKey) return json({ ok: false, error: "Missing apiKey" }, 400);
  if (!base) return json({ ok: false, error: "Missing baseUrl" }, 400);

  try {
    if (prov === "gemini") {
      const root = base.replace(/\/openai\/?$/, "");
      const r = await fetch(`${root}/models?key=${encodeURIComponent(apiKey)}`);
      const j: any = await r.json().catch(() => ({}));
      if (!r.ok) return json({ ok: false, error: j?.error?.message || ("Gemini HTTP " + r.status), status: r.status }, 200);
      const ids = (j.models || []).map((m: any) => String(m.name || "").replace(/^models\//, ""));
      const models = clean(ids, "gemini");
      return json({ ok: true, provider: prov, count: models.length, models });
    }

    const r = await fetch(`${base}/models`, {
      headers: { Authorization: `Bearer ${apiKey}` },
    });
    const j: any = await r.json().catch(() => ({}));
    if (!r.ok) {
      const msg = j?.error?.message || j?.error || ("Provider HTTP " + r.status);
      return json({ ok: false, error: String(msg).slice(0, 400), status: r.status }, 200);
    }
    const arr = j.data || j.models || [];
    const ids = arr.map((m: any) => m.id || m.name || "");
    const models = clean(ids, prov);
    return json({ ok: true, provider: prov, count: models.length, models });
  } catch (e) {
    return json({ ok: false, error: "Fetch failed: " + (e as Error).message }, 200);
  }
});
