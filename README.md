# Nova — Free AI Chatbot with Internet Browsing (phone-only, ₹0)

A chatbot that runs **entirely from your phone browser** — no PC, no money.
It chats with an AI model (your free API key), searches the web, opens pages,
and follows links on its own. A heavier "real click/hold" agent is included for
free cloud VMs.

**You need only:** an iPhone or Android phone/tablet + a browser. That's it.

---

## ⚠️ The honest truth about "RAM" and GitHub (read this first, bruh)

You asked for *"complete access to internet, give it RAM from my device or
cloud, autonomous browsing, click/hold"*. Here's how that actually works —
there are 3 levels, and **no single free thing does all of it**:

| Level | What it can do | Where it runs | Cost |
|---|---|---|---|
| **1. Chatbot page** (`index.html`) | Chat, **search the web, open pages, follow links** (read-only browsing) | GitHub Pages (static files) + your phone's browser | **Free, forever** |
| **2. + Cloudflare Worker** (`worker.js`) | Same, but browsing is **reliable** (no CORS blocks, works on almost any site) | Cloudflare's free servers (100,000 req/day) | **Free, no card** |
| **3. Real click/hold agent** (`agent/agent.py`) | **Really clicks, press-and-holds, types, scrolls** a real Chromium browser using screenshots | A free cloud VM: GitHub Actions, Oracle Cloud Free, or Colab | **Free** |

**Why GitHub Pages alone can't "give RAM" or click:**
GitHub Pages only serves static files (HTML/JS). It has **no server, no RAM,
no CPU, and no browser** — it cannot click anything or run code for you.
Your *phone's browser* does the thinking for Level 1, and the AI model itself
runs on Groq/Google's servers (that's what your API key pays for — free tier).

So the correct free setup is: **GitHub Pages (hosting) + Cloudflare Worker
(browsing backend) + free API key (brain) + optional GitHub Actions VM
(real clicking)**. This repo gives you all of it. Total cost: **₹0**.

---

## 🚀 Setup — Level 1+2 in ~10 minutes, only on your phone

### Step 1 · Get a FREE API key (pick one, no credit card)

**Option A — Groq (recommended, fastest, free):**
1. Open **console.groq.com** → Sign up (Google login is easiest)
2. Left menu → **API Keys** → **Create API Key** → copy it (starts with `gsk_…`)

**Option B — Google Gemini (free):**
1. Open **aistudio.google.com/apikey** → Sign in → **Create API key** → copy it (starts with `AIza…`)

**Option C — OpenRouter free models:**
1. Open **openrouter.ai** → Sign up → **Settings → API Keys** → Create → copy it

> ⚠️ Keep your key secret. Anyone who has it can use your free quota. It is
> stored **only on your device** in this chatbot — never upload it to GitHub.

### Step 2 · Put this chatbot on GitHub (from your phone browser)

1. Open **github.com** in your phone browser → Sign up free (no card)
2. Tap **+** (top right) → **New repository** → name it `nova-chatbot` → **Public** → Create
3. In your new repo: **Add file → Upload files** → select the files from this
   kit (`index.html`, `README.md`, `worker.js`, and the `agent` + `.github`
   folders — on Android, upload via your file manager; on iPhone, upload from
   the Files app) → **Commit changes**
4. Go to **Settings → Pages** → under "Build and deployment", Source:
   **Deploy from a branch** → Branch: `main`, Folder: `/ (root)` → **Save**
5. Wait ~1 minute, then open your site: `https://YOUR-USERNAME.github.io/nova-chatbot/`

> 💡 Don't have the files on your phone yet? You downloaded the kit ZIP from
> Manus — unzip it in your Files app first, then upload.

### Step 3 · Add your key and chat

1. Open your GitHub Pages link → tap **⚙️ Settings**
2. Pick **Groq** (or your provider) → paste your key → **Save**
3. Type: *"Search the web for today's top tech news"* — watch it search & browse!

That's it — Level 1 works. (You don't even need Level 2 for most sites.)

### Step 4 (recommended) · Free browsing backend on Cloudflare (Level 2)

Free proxies sometimes block. The included Worker fixes that — free, no card:

1. Open **dash.cloudflare.com** → Sign up free
2. Left menu → **Workers & Pages** → **Create** → **Worker** → name it `nova-browse` → **Deploy**
3. Tap **Edit code** → delete everything → paste the full contents of `worker.js` → **Deploy**
4. Copy your Worker URL, e.g. `https://nova-browse.you.workers.dev`
5. In Nova → **⚙️ Settings** → paste it into "Browsing backend" → **Save**

Now browsing works on almost any website. Free tier = 100,000 requests/day.

---

## 🤖 Level 3 — Real clicking & holding agent (free cloud VM)

For tasks that need an actual browser (clicking buttons, press-and-hold
sliders, filling forms, screenshots), use `agent/agent.py`. It drives a real
Chromium with Playwright; your LLM brain decides each click from a screenshot.

**Easiest free way — GitHub Actions (uses this repo's own free VM):**

1. In your GitHub repo → **Settings → Secrets and variables → Actions** →
   **New repository secret** → Name: `LLM_API_KEY`, Value: your Groq key → Add
   *(never paste the key into code — only into Secrets)*
2. Go to the **Actions** tab → **Run Nova browsing agent** → **Run workflow** →
   type your goal, e.g. *"Search for cheap flights Delhi to Goa under 6000 and list the best 3"* → **Run**
3. After a few minutes, open the finished run → download the
   `nova-agent-result` artifact → read `agent_result.txt`

GitHub gives ~2,000 free Action minutes/month on public repos — plenty.

**Other free VMs (persistent, your RAM lives there):**

| Service | Free RAM | Notes |
|---|---|---|
| **Oracle Cloud Always Free** | 1–4 GB | Best persistent option. Create an `Ampere A1` or micro VM, then `pip install playwright openai && playwright install chromium` and run `python agent.py "your goal"` |
| **Google Colab** | ~12 GB (temporary) | Quick tests only; sessions expire |
| **Termux on your Android** | your device's RAM | Works but slow; the phone must stay on |

### 🎭 Level 3b — Playwright server inside Nova (real browser + saved logins, on GitHub)

`agent/server.py` is a small server that gives the Nova chat itself a real
Chromium browser: JS-rendered pages, clicks, holds, typing — and
**persistent login profiles**. Log into a site **once**, and that session
(cookies + localStorage) is saved on the server **and backed up to your
private Supabase Storage vault**, so it survives restarts and is reused for
every later browse.

**Setup on GitHub Codespaces (free — no Oracle, no VM, no card):**

You already have GitHub. Codespaces gives you a real cloud computer in the
browser (2-core, ~8 GB RAM) with **60 free hours/month** — plenty to run
Chromium while you use Nova.

1. **Add two Codespaces secrets** (github.com → your profile Settings →
   **Codespaces** → Secrets → New secret):
   - `NOVA_BROWSER_TOKEN` — invent any secret string (you'll paste the same
     value into Nova Settings)
   - `SUPABASE_SERVICE_KEY` — Supabase Dashboard → your project →
     Project Settings → API → **service_role** key. This unlocks the login
     vault. ⚠️ It bypasses database security — it lives ONLY in Codespaces
     secrets, never in Nova or git.
2. **Open this repo in Codespaces:** on the repo page tap **Code → Codespaces
   → Create codespace**. The `.devcontainer` auto-installs Python,
   Playwright + Chromium on first start (~3–5 min).
3. **Start the server:** in the Codespaces terminal run
   `bash agent/codespace-start.sh`
4. **Copy the URL:** open the **PORTS** tab (bottom panel), find port
   **8765**, set Visibility to **Public**, copy its **https** URL.
5. **In Nova:** **⚙️ Settings → 🎭 Playwright browser server** → paste URL +
   token → **🎭 Test Playwright server** → Save. Turn on the **🎭 Playwright**
   toggle under the chat box.

Keep the Codespace running while browsing with Nova. It auto-stops after
idle time (raise it in Settings → Codespaces if you like) — when it stops,
your hours stop too. On the next start, tap **Resume**, re-run the start
script, and paste the (possibly new) URL into Nova again. Your logins come
back automatically from the Supabase vault.

> Alternatives that also work with the same `agent/server.py`:
> any Linux VM via `bash agent/install.sh`, your Android tablet via Termux +
> a Cloudflare Tunnel, or Google Colab + tunnel. The Supabase vault works
> with all of them — set `SUPABASE_URL` + `SUPABASE_SERVICE_KEY` in the
> server's environment.

**🔐 Logging in once (secure — never via chat):**

1. In Nova Settings → 🎭 Playwright, fill **Login page URL** + **username/email**
   + **password** in the 🔐 panel and tap **Log in once & save session**.
2. Your password is sent **straight to your own browser server's `/login`
   endpoint**, which fills the form itself. It is **never sent to the AI**,
   never stored by Nova, and the field clears immediately after. Only the
   resulting session cookies are saved — in the server profile folder
   (`agent/profiles/<profile>/`, git-ignored) **and** backed up to your
   private Supabase bucket `nova-profiles` (treat both like passwords).
3. After that, just ask Nova things like *"Use the real browser to check my
   orders on …"* — it opens already signed in. Use a different **profile
   name** for different accounts/sites.

> ⚠️ **Never type a password into the chat box.** Nova's instructions forbid
> the AI from asking for or typing passwords. Normal username/password forms
> work best; sites with CAPTCHA, 2FA, or "Sign in with Google" buttons may
> still block automated sign-in — Nova will report what happened.
> The server is headless, so there is no visual "type it yourself" window;
> `/login` is the safe handoff. (A future upgrade could add a remote-view
> handoff for CAPTCHA/2FA sites.)

Security: the token protects the server — anyone with URL+token can browse
as your saved logins. Keep it secret, always use HTTPS (Codespaces
forwarding is HTTPS), and delete profiles you no longer need — deleting in
Nova removes both the local profile and its Supabase vault backup.

---

## 📁 Files in this kit

| File | What it is |
|---|---|
| `index.html` | The chatbot (Level 1). Open it / host it on GitHub Pages. Works offline-ish for single file too. |
| `worker.js` | Cloudflare Worker browsing backend (Level 2). Free 100k req/day. |
| `agent/agent.py` | Real Chromium click/hold/type agent (Level 3) for VMs. |
| `agent/server.py` | Playwright browser server for Nova (Level 3b) — browse/act/goal/login + Supabase vault sync. |
| `agent/codespace-start.sh` | One-tap start for the Playwright server inside GitHub Codespaces. |
| `.devcontainer/devcontainer.json` | Codespaces config: auto-installs everything, forwards port 8765 as public HTTPS. |
| `.github/workflows/agent-run.yml` | Run the Level-3 agent from the Actions tab, phone-friendly. |
| `.github/workflows/pages.yml` | Auto-deploy the chatbot to GitHub Pages (alternative to Step 2.4). |

## 🔒 Safety & limits

- Your API key lives **only in your phone's browser** (localStorage) for the
  chatbot, and only in **GitHub Secrets** for the agent. Never commit it.
- Free tiers have daily limits (Groq/Gemini). If you hit one, wait or switch provider in Settings.
- The agent browses public pages only — don't give it passwords or payment details.
- Some sites (banking, login-walled) block bots; that's normal and expected.

## ❓ Troubleshooting

- **"No API key" / 401 errors** → Re-copy the key in Settings; make sure no spaces.
- **Chat works but browsing fails** → Do Step 4 (Cloudflare Worker). Some sites block free proxies.
- **Model errors** → In Settings, use the default model for your provider.
- **Page is blank on GitHub Pages** → Wait 1–2 min after enabling Pages; hard-refresh.

Made for phone-only builders. ₹0, no PC, no card. 🧑‍💻📱

---

## ✅ Supabase setup (already deployed for mayankgit9)

This repo's chatbot is pre-wired to a **Supabase Edge Function** browsing backend:

- **Function:** `nova-browse` on project `kwavmbowgvgphaccrqlc` (ap-south-1, Mumbai)
- **URL:** `https://kwavmbowgvgphaccrqlc.supabase.co/functions/v1/nova-browse?url=<encoded-url>`
- **Source:** `supabase/functions/nova-browse/index.ts` (Deno) — same logic as `worker.js`
- **Auth:** `verify_jwt: false` (public, CORS `*`) so the phone chatbot can call it without a Supabase key
- **Verified live:** health check + fetching `https://example.com` returns HTTP 200

Redeploy anytime: `supabase functions deploy nova-browse --no-verify-jwt`
or via MCP `deploy_edge_function` with `verify_jwt:false`.

Cloudflare alternative: deploy `worker.js` to Cloudflare Workers and paste its
URL into Nova → Settings → Browsing backend to override the Supabase default.

### Architecture (final, all free)

```
Phone browser (index.html on GitHub Pages / raw file)
  ├─ Chat brain ──────► Groq / Gemini free API (your key, on-device only)
  ├─ Search + pages ──► Supabase Edge Function nova-browse (server-side fetch, no CORS)
  │                     └─ fallback: Cloudflare Worker / free proxies
  └─ Real click/hold ─► GitHub Actions VM → agent/agent.py (Playwright Chromium)
```

---

## 🆕 v2 — Muse-style UI + Google sign-in (current)

- **UI:** Muse-inspired warm design — a living animated orb avatar (the "pfp":
  breathing idle, blinking eyes, rings when listening, fast swirl when thinking,
  talking mouth when replying), customizable aura colors + name, idea cards,
  one long friendly conversation. Original CSS/SVG implementation.
- **Cloudflare removed:** GitHub Pages is live, and browsing runs on the
  **Supabase Edge Function** `nova-browse`. `worker.js` was deleted from the repo.
- **Google sign-in (Supabase Auth):** 👤 Account → Continue with Google.
  Scopes: `gmail.readonly` + `calendar.readonly`, `access_type=offline`.
  Nova uses the session `provider_token` via the `google-mail` Edge Function to
  list/search/read your Gmail and list Calendar events — read-only, token never
  stored by Nova, only used server-side inside your own Supabase project.

### Google sign-in setup (site owner, one time, free)
1. **Google Cloud Console** (console.cloud.google.com) → create/select a project
   → APIs & Services → OAuth consent screen (External, app name "Nova") →
   enable **Gmail API** + **Google Calendar API** → Credentials → Create
   **OAuth client ID (Web application)**:
   - Authorized JavaScript origins: `https://mayankgit9.github.io`
   - Authorized redirect URIs: `https://kwavmbowgvgphaccrqlc.supabase.co/auth/v1/callback`
2. **Supabase Dashboard** → your project (`kwavmbowgvgphaccrqlc`) →
   Authentication → Providers → Google → enable → paste Client ID + Secret → Save.
3. **Supabase** → Authentication → URL Configuration →
   Site URL: `https://mayankgit9.github.io/nova-chatbot/`
   Redirect URLs: add the same Pages URL (and `https://mayankgit9.github.io/nova-chatbot/**` if offered).
4. In Nova: 👤 Account → Continue with Google → allow Gmail/Calendar.
   (For a refresh token, Google needs `access_type=offline` + `prompt=consent` —
   already set in the code. If Gmail later says “reconnect”, sign out/in again.)

> Note: Supabase shows `<ref>.supabase.co` on Google's consent screen unless you
> add a custom auth domain + brand verification in Google — optional, cosmetic.

---

## 🆕 v3 — Real Muse-style character avatar + reliable live models

- **Avatar:** replaced the gradient orb with a fluffy cream companion
  character (hooded rounded body, tiny face, stubby arms holding a glowing
  orb — like Meta Muse's customizable avatar). Inline SVG + CSS states:
  idle bob/blink, thinking look-up + spinning orb, listening lean-in,
  speaking bounce with open mouth, browsing wiggle, happy jump-wave on tap.
  Customize (🎨): 8 fur colors, accessories (headphones / cowboy hat / bow /
  crown — Muse-style outfits), 5 orb colors, name. Mini-buddy pfp appears in
  the header and beside every Nova bubble.
- **Models fixed:** new Supabase Edge Function **`nova-models`** fetches your
  provider's model list server-side (no browser CORS/ad-blocker failures),
  filtered to chat models. Frontend tries Supabase first, direct browser call
  only as fallback. Verified: invalid Groq key → clean error; OpenRouter →
  477 models returned.
