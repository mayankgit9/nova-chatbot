// Nova google-mail — Supabase Edge Function (Deno)
// Lets the signed-in user's AI use THEIR Google account (Gmail + Calendar)
// through the Supabase `provider_token` from Google sign-in.
//
// Security model (important):
// - The browser NEVER sends the raw Google token to a random server.
//   It sends the Supabase session JWT (Authorization header).
// - This function verifies the JWT with Supabase Auth, then reads the
//   Google provider_token server-side via auth.getUser() -> identities.
//   Actually: provider_token is only available right after OAuth callback
//   in the browser session. So the browser passes it once over HTTPS to
//   THIS function (same Supabase project), and this function validates the
//   Supabase JWT first, then calls Google on the user's behalf.
// - Tokens are never logged, never stored in the DB by this function.
//
// Endpoint: POST /functions/v1/google-mail
// Body: { "token": "<google provider_token>", "action": "list_emails|read_email|search_emails|list_events", "query"?: "...", "id"?: "...", "maxResults"?: 10 }
// Header: Authorization: Bearer <supabase session access_token>  (required)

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

async function googleFetch(token: string, path: string, init?: RequestInit) {
  const res = await fetch(`https://gmail.googleapis.com/gmail/v1/${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  const text = await res.text();
  let data: unknown;
  try { data = JSON.parse(text); } catch { data = { raw: text.slice(0, 2000) }; }
  return { status: res.status, data };
}

async function calendarFetch(token: string, path: string) {
  const res = await fetch(`https://www.googleapis.com/calendar/v3/${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const text = await res.text();
  let data: unknown;
  try { data = JSON.parse(text); } catch { data = { raw: text.slice(0, 2000) }; }
  return { status: res.status, data };
}

function decodeBase64Url(input: string): string {
  const b64 = input.replace(/-/g, "+").replace(/_/g, "/");
  const padded = b64 + "=".repeat((4 - (b64.length % 4)) % 4);
  return atob(padded);
}

function parseMessage(msg: any) {
  const headers: Record<string, string> = {};
  for (const h of msg?.payload?.headers || []) headers[h.name] = h.value;
  let body = "";
  const walk = (part: any) => {
    if (!part) return;
    if (part.mimeType === "text/plain" && part.body?.data) {
      body += decodeBase64Url(part.body.data) + "\n";
    }
    for (const p of part.parts || []) walk(p);
  };
  walk(msg?.payload);
  return {
    id: msg?.id,
    from: headers["From"] || "",
    to: headers["To"] || "",
    subject: headers["Subject"] || "",
    date: headers["Date"] || "",
    snippet: msg?.snippet || "",
    body: body.slice(0, 8000),
  };
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: corsHeaders });
  if (req.method !== "POST") return json({ error: "POST only" }, 405);

  const supabaseUrl = Deno.env.get("SUPABASE_URL") || "";
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY") || "";
  const authHeader = req.headers.get("Authorization") || "";
  if (!authHeader.startsWith("Bearer ") || !supabaseUrl) {
    return json({ error: "Missing Supabase session. Sign in with Google first." }, 401);
  }

  // Verify the Supabase JWT belongs to a real user of this project.
  try {
    const userRes = await fetch(`${supabaseUrl}/auth/v1/user`, {
      headers: { Authorization: authHeader, apikey: anonKey },
    });
    if (!userRes.ok) return json({ error: "Invalid session. Sign in again." }, 401);
  } catch {
    return json({ error: "Could not verify session." }, 502);
  }

  let payload: any;
  try { payload = await req.json(); } catch { return json({ error: "Invalid JSON body" }, 400); }
  const token: string = payload?.token || "";
  const action: string = payload?.action || "list_emails";
  if (!token) return json({ error: "Missing Google token. Reconnect Google." }, 400);

  try {
    if (action === "list_emails" || action === "search_emails") {
      const q = action === "search_emails" ? (payload.query || "") : "in:inbox";
      const max = Math.min(Number(payload.maxResults || 10), 25);
      const list = await googleFetch(token, `users/me/messages?maxResults=${max}&q=${encodeURIComponent(q)}`);
      if (list.status !== 200) return json({ error: "Gmail error", status: list.status, detail: list.data }, list.status);
      const ids = ((list.data as any)?.messages || []).map((m: any) => m.id);
      const messages = [];
      for (const id of ids) {
        const one = await googleFetch(token, `users/me/messages/${id}?format=full`);
        if (one.status === 200) messages.push(parseMessage(one.data));
      }
      return json({ ok: true, action, query: q, count: messages.length, messages });
    }

    if (action === "read_email") {
      const id = String(payload.id || "");
      if (!id) return json({ error: "Missing email id" }, 400);
      const one = await googleFetch(token, `users/me/messages/${id}?format=full`);
      if (one.status !== 200) return json({ error: "Gmail error", status: one.status, detail: one.data }, one.status);
      return json({ ok: true, action, message: parseMessage(one.data) });
    }

    if (action === "list_events") {
      const cal = await calendarFetch(token, `calendars/primary/events?timeMin=${new Date().toISOString()}&maxResults=10&singleEvents=true&orderBy=startTime`);
      if (cal.status !== 200) return json({ error: "Calendar error", status: cal.status, detail: cal.data }, cal.status);
      const items = ((cal.data as any)?.items || []).map((e: any) => ({
        summary: e.summary || "(no title)",
        start: e.start?.dateTime || e.start?.date || "",
        end: e.end?.dateTime || e.end?.date || "",
        location: e.location || "",
        description: (e.description || "").slice(0, 500),
      }));
      return json({ ok: true, action, count: items.length, events: items });
    }

    return json({ error: `Unknown action: ${action}` }, 400);
  } catch (err) {
    return json({ error: "Google call failed: " + (err as Error).message }, 502);
  }
});
