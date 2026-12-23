/**
 * Nova browsing backend — FREE on Cloudflare Workers (100,000 requests/day, no card).
 *
 * Why: GitHub Pages is a static host. It cannot fetch other websites for you
 * (CORS blocks it) and cannot run a real browser. This tiny Worker sits in the
 * middle: your chatbot asks the Worker, the Worker fetches the page server-side
 * and returns it. No API key needed for the Worker itself.
 *
 * Deploy (2 minutes, phone-friendly):
 *   1. dash.cloudflare.com → sign up free (no card)
 *   2. Left menu: Workers & Pages → Create → Worker → name it "nova-browse"
 *   3. Delete the sample code, paste ALL of this file, click Deploy
 *   4. Copy the URL it gives you (https://nova-browse.<you>.workers.dev)
 *   5. In Nova → Settings → "Browsing backend" → paste that URL → Save
 *
 * Optional safety: set ALLOWED_ORIGIN to your GitHub Pages domain,
 * e.g. "https://yourusername.github.io" — then only your site can use it.
 */

const ALLOWED_ORIGIN = "*"; // change to "https://YOURNAME.github.io" after deploying your site

function corsHeaders(request) {
  const origin = request.headers.get("Origin") || "";
  const allow = ALLOWED_ORIGIN === "*" ? "*" : ALLOWED_ORIGIN;
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}

export default {
  async fetch(request) {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { headers: corsHeaders(request) });
    }

    if (url.pathname === "/" || url.pathname === "/health") {
      return new Response("Nova browse backend is running. Use /?url=<encoded-url>\n", {
        headers: { "Content-Type": "text/plain", ...corsHeaders(request) },
      });
    }

    const target = url.searchParams.get("url");
    if (!target) {
      return new Response(JSON.stringify({ error: "Missing ?url= parameter" }), {
        status: 400,
        headers: { "Content-Type": "application/json", ...corsHeaders(request) },
      });
    }

    let parsed;
    try {
      parsed = new URL(target);
    } catch {
      return new Response(JSON.stringify({ error: "Invalid URL" }), {
        status: 400,
        headers: { "Content-Type": "application/json", ...corsHeaders(request) },
      });
    }
    if (!["http:", "https:"].includes(parsed.protocol)) {
      return new Response(JSON.stringify({ error: "Only http/https URLs allowed" }), {
        status: 400,
        headers: { "Content-Type": "application/json", ...corsHeaders(request) },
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
          ...corsHeaders(request),
        },
      });
    } catch (err) {
      return new Response(JSON.stringify({ error: "Fetch failed: " + err.message }), {
        status: 502,
        headers: { "Content-Type": "application/json", ...corsHeaders(request) },
      });
    }
  },
};
