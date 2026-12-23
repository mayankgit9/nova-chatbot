// Nova browse backend — Supabase Edge Function (Deno)
// Same job as worker.js (Cloudflare), but runs on Supabase's free tier.
// Deploy: supabase functions deploy nova-browse --no-verify-jwt
// Or via the Supabase MCP deploy_edge_function tool (verify_jwt: false).
//
// Why: GitHub Pages is static — it cannot fetch other websites (CORS).
// This function fetches server-side and returns the page to the chatbot.
//
// Usage: GET https://<ref>.supabase.co/functions/v1/nova-browse?url=<encoded-url>
//        (no Authorization header needed when verify_jwt is off)

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, apikey",
};

Deno.serve(async (req: Request) => {
  const url = new URL(req.url);

  if (req.method === "OPTIONS") {
    return new Response(null, { headers: corsHeaders });
  }

  if (url.pathname.endsWith("/health") || url.searchParams.get("health")) {
    return new Response("Nova browse backend (Supabase) is running.\n", {
      headers: { "Content-Type": "text/plain", ...corsHeaders },
    });
  }

  const target = url.searchParams.get("url");
  if (!target) {
    return new Response(JSON.stringify({ error: "Missing ?url= parameter" }), {
      status: 400,
      headers: { "Content-Type": "application/json", ...corsHeaders },
    });
  }

  let parsed: URL;
  try {
    parsed = new URL(target);
  } catch {
    return new Response(JSON.stringify({ error: "Invalid URL" }), {
      status: 400,
      headers: { "Content-Type": "application/json", ...corsHeaders },
    });
  }
  if (!["http:", "https:"].includes(parsed.protocol)) {
    return new Response(JSON.stringify({ error: "Only http/https URLs allowed" }), {
      status: 400,
      headers: { "Content-Type": "application/json", ...corsHeaders },
    });
  }

  try {
    const upstream = await fetch(parsed.toString(), {
      redirect: "follow",
      headers: {
        "User-Agent":
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
      },
    });

    const body = await upstream.text();
    return new Response(body.slice(0, 2_000_000), {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("Content-Type") || "text/html; charset=utf-8",
        "X-Nova-Upstream-Status": String(upstream.status),
        "Cache-Control": "no-store",
        ...corsHeaders,
      },
    });
  } catch (err) {
    return new Response(
      JSON.stringify({ error: "Fetch failed: " + (err as Error).message }),
      {
        status: 502,
        headers: { "Content-Type": "application/json", ...corsHeaders },
      },
    );
  }
});
