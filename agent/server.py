#!/usr/bin/env python3
"""
Nova Browser Server — real Playwright browsing for the Nova chatbot.

Why this exists: GitHub Pages is static files (no RAM, no browser) and
Supabase Edge Functions can't run Chromium. This small server runs on a
free VM (Oracle Cloud Always Free recommended) and gives Nova:
  - JS-rendered page reading (unlike the fetch proxy)
  - click / hold / type / scroll actions
  - PERSISTENT LOGIN: log into a site once, the session (cookies) is saved
    in a profile folder on disk and reused for every later browse.

API (JSON):
  GET  /health                                   -> {ok:true}
  POST /browse  {url, profile?}                  -> {url,title,text,links,profile}
  POST /act     {action, args, profile?}         -> {url,title,text,links,...}
  POST /goal    {goal, steps?, profile?, apiKey?, model?, baseUrl?}
                                                 -> {summary, history, url, profile}
  POST /login   {url, username?, password?, profile?}
                                                 -> opens the page and fills the
                                                    login form DIRECTLY (no LLM
                                                    ever sees the password),
                                                    submits, returns a snapshot.
                                                    The resulting session cookies
                                                    persist in the profile.
  GET  /profiles                                 -> [{name, updated, sites:[...]}]
  POST /profiles {name, action:"delete"}         -> delete a saved login profile

Auth: set NOVA_BROWSER_TOKEN on the server; clients send header
X-Nova-Token. If the env var is unset, no token is required (home use).

Run:
  pip install playwright flask
  playwright install --with-deps chromium
  NOVA_BROWSER_TOKEN=your-secret python3 server.py   # listens on 0.0.0.0:8765

Security: this server can open any URL and act on pages. Keep the token
secret, use HTTPS (put it behind Caddy/nginx or a tunnel), and never share
the URL+token. Profiles store login cookies — treat the profiles/ folder
like passwords.
"""

import json
import os
import queue
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request
from playwright.sync_api import sync_playwright

PORT = int(os.environ.get("NOVA_BROWSER_PORT", "8765"))
TOKEN = os.environ.get("NOVA_BROWSER_TOKEN", "")
BASE_DIR = Path(__file__).resolve().parent
PROFILES_DIR = BASE_DIR / "profiles"
PROFILES_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-Nova-Token",
}


@app.after_request
def _cors(resp):
    for k, v in CORS_HEADERS.items():
        resp.headers[k] = v
    return resp


@app.before_request
def _preflight():
    if request.method == "OPTIONS":
        return ("", 204)


_lock = threading.Lock()          # one browser at a time (small free VM)
_state = {"pw": None, "contexts": {}, "pages": {}}
_jobs = queue.Queue()


def run_in_browser(fn, *args):
    """Playwright's SYNC api is greenlet-based and must run in ONE dedicated
    thread. Flask request threads cannot touch it ('Cannot switch to a
    different thread'). So every browser job goes through this queue and
    the result/exception comes back here."""
    box = {}
    done = threading.Event()
    _jobs.put((fn, args, box, done))
    if not done.wait(timeout=180):
        raise TimeoutError("Browser job timed out after 180s")
    if "error" in box:
        raise box["error"]
    return box.get("result")


def _browser_worker():
    _state["pw"] = sync_playwright().start()
    print("Browser thread ready.", flush=True)
    while True:
        fn, args, box, done = _jobs.get()
        try:
            box["result"] = fn(*args)
        except Exception as e:  # noqa: BLE001 - returned to caller
            box["error"] = e
        finally:
            done.set()


def profile_dir(name: str) -> Path:
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", (name or "default").strip())[:64] or "default"
    d = PROFILES_DIR / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_page(profile: str):
    """Return (page, ctx) for a persistent profile — this is what makes
    'login once' work: Chromium keeps cookies/localStorage on disk."""
    pw = _state["pw"]
    if profile not in _state["pages"]:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir(profile)),
            headless=True,
            viewport={"width": 1280, "height": 800},
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
        )
        page = ctx.new_page()
        page.goto("about:blank")
        _state["contexts"][profile] = ctx
        _state["pages"][profile] = page
    return _state["pages"][profile]


def page_snapshot(page, limit=12000):
    try:
        data = page.evaluate("""(limit) => {
            const text = document.body ? document.body.innerText : '';
            const links = [];
            document.querySelectorAll('a[href]').forEach(a => {
                const href = a.href; const t = (a.innerText||'').trim().slice(0,80);
                if (href.startsWith('http') && !links.find(l=>l.href===href)) links.push({text:t, href});
            });
            const inputs = [];
            document.querySelectorAll('input, textarea, select').forEach(el => {
                const lab = el.labels && el.labels[0] ? (el.labels[0].innerText||'').trim().slice(0,60) : '';
                inputs.push({type: el.type||el.tagName.toLowerCase(), name: el.name||'',
                             id: el.id||'', placeholder: el.placeholder||'', label: lab});
            });
            return {title: document.title || '', text: text.slice(0, limit),
                    links: links.slice(0,40), inputs: inputs.slice(0,25)};
        }""", limit)
    except Exception as e:
        data = {"title": "", "text": "", "links": [], "inputs": [], "error": str(e)}
    data["url"] = page.url
    return data


def do_action(page, action, args):
    args = args or {}
    if action == "goto":
        url = args.get("url", "")
        if not re.match(r"https?://", url):
            url = "https://" + url
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(1200)
    elif action == "click":
        page.mouse.click(float(args.get("x", 640)), float(args.get("y", 400)))
        page.wait_for_timeout(900)
    elif action == "click_text":
        page.get_by_text(str(args.get("text", "")), exact=False).first.click(timeout=8000)
        page.wait_for_timeout(900)
    elif action == "hold":
        x, y = float(args.get("x", 640)), float(args.get("y", 400))
        page.mouse.move(x, y); page.mouse.down()
        page.wait_for_timeout(int(float(args.get("seconds", 2)) * 1000))
        page.mouse.up(); page.wait_for_timeout(900)
    elif action == "type":
        page.keyboard.type(str(args.get("text", "")), delay=40)
    elif action == "fill":
        page.get_by_label(args.get("label", "")).first.fill(str(args.get("text", "")), timeout=8000) \
            if args.get("label") else page.keyboard.type(str(args.get("text", "")), delay=20)
        page.wait_for_timeout(400)
    elif action == "fill_selector":
        page.locator(str(args.get("selector", ""))).first.fill(str(args.get("text", "")), timeout=8000)
        page.wait_for_timeout(400)
    elif action == "click_selector":
        page.locator(str(args.get("selector", ""))).first.click(timeout=8000)
        page.wait_for_timeout(900)
    elif action == "key":
        page.keyboard.press(str(args.get("key", "Enter"))); page.wait_for_timeout(700)
    elif action == "scroll":
        page.mouse.wheel(0, int(args.get("dy", 600))); page.wait_for_timeout(700)
    elif action == "back":
        page.go_back(); page.wait_for_timeout(900)
    elif action == "wait":
        page.wait_for_timeout(int(float(args.get("seconds", 2)) * 1000))
    else:
        raise ValueError(f"Unknown action: {action}")


def check_token():
    if not TOKEN:
        return None
    if request.headers.get("X-Nova-Token", "") != TOKEN:
        return jsonify({"ok": False, "error": "Bad or missing X-Nova-Token"}), 401
    return None


@app.before_request
def _guard():
    if request.path == "/health":
        return None
    return check_token()


@app.get("/health")
def health():
    return jsonify({"ok": True, "service": "nova-browser", "profiles": len(_state["pages"])})


@app.post("/browse")
def browse():
    body = request.get_json(silent=True) or {}
    profile = body.get("profile") or "default"
    def job():
        page = get_page(profile)
        do_action(page, "goto", {"url": body.get("url", "")})
        return page_snapshot(page)
    try:
        snap = run_in_browser(job)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    snap.update({"ok": True, "profile": profile})
    return jsonify(snap)


@app.post("/act")
def act():
    body = request.get_json(silent=True) or {}
    profile = body.get("profile") or "default"
    def job():
        page = get_page(profile)
        do_action(page, body.get("action", ""), body.get("args", {}))
        return page_snapshot(page)
    try:
        snap = run_in_browser(job)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    snap.update({"ok": True, "profile": profile})
    return jsonify(snap)


# CSS selectors tried, in order, for the username/email field on a login form.
_USER_SELECTORS = [
    'input[type="email"]',
    'input[name*="user" i]', 'input[id*="user" i]',
    'input[name*="email" i]', 'input[id*="email" i]',
    'input[name*="login" i]', 'input[id*="login" i]',
    'input[autocomplete="username"]', 'input[autocomplete="email"]',
    'input[type="text"]',
]
_PASS_SELECTORS = ['input[type="password"]', 'input[name*="pass" i]', 'input[id*="pass" i]']
_SUBMIT_SELECTORS = ['button[type="submit"]', 'input[type="submit"]']
_SUBMIT_TEXTS = ["Sign in", "Log in", "Login", "Continue", "Next"]


def _try_fill(page, selectors, value):
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0 and loc.is_visible():
                loc.fill(value, timeout=3000)
                return True
        except Exception:
            continue
    return False


@app.post("/login")
def login():
    """Log in ONCE, securely: the browser fills the form directly.

    The username/password in this request go straight into the page —
    they are never sent to any LLM, never logged, and never stored
    (only the resulting session cookies persist, in the profile).
    Body: {url, username?, password?, profile?}
    """
    body = request.get_json(silent=True) or {}
    profile = body.get("profile") or "default"
    url = body.get("url", "")
    username = str(body.get("username", "") or "")
    password = str(body.get("password", "") or "")

    def job():
        page = get_page(profile)
        do_action(page, "goto", {"url": url})
        filled_user = _try_fill(page, _USER_SELECTORS, username) if username else False
        filled_pass = _try_fill(page, _PASS_SELECTORS, password) if password else False
        submitted = False
        if username or password:
            clicked = False
            for sel in _SUBMIT_SELECTORS:
                try:
                    loc = page.locator(sel).first
                    if loc.count() > 0 and loc.is_visible():
                        loc.click(timeout=3000); clicked = True; break
                except Exception:
                    continue
            if not clicked:
                for txt in _SUBMIT_TEXTS:
                    try:
                        page.get_by_text(txt, exact=False).first.click(timeout=2500)
                        clicked = True; break
                    except Exception:
                        continue
            if clicked:
                submitted = True
                page.wait_for_timeout(3000)
        snap = page_snapshot(page)
        snap["login"] = {"usernameFilled": filled_user,
                         "passwordFilled": filled_pass, "submitted": submitted}
        return snap

    try:
        snap = run_in_browser(job)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    snap.update({"ok": True, "profile": profile})
    return jsonify(snap)


@app.get("/profiles")
def profiles():
    out = []
    for d in sorted(PROFILES_DIR.iterdir()):
        if not d.is_dir():
            continue
        mtime = datetime.fromtimestamp(d.stat().st_mtime, timezone.utc).isoformat()
        out.append({"name": d.name, "updated": mtime})
    return jsonify({"ok": True, "profiles": out})


@app.post("/profiles")
def profiles_manage():
    body = request.get_json(silent=True) or {}
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", (body.get("name") or "").strip())[:64]
    if body.get("action") == "delete" and name:
        with _lock:
            def close_job():
                ctx = _state["contexts"].pop(name, None)
                _state["pages"].pop(name, None)
                if ctx:
                    try: ctx.close()
                    except Exception: pass
            try: run_in_browser(close_job)
            except Exception: pass
        import shutil
        shutil.rmtree(PROFILES_DIR / name, ignore_errors=True)
        return jsonify({"ok": True, "deleted": name})
    return jsonify({"ok": False, "error": "Unknown action"}), 400


AGENT_SYSTEM = """You are a browser-control agent inside Nova. You see page text and the current URL.
Reply with ONLY a JSON object, no other text:
{"action": "...", "args": {...}, "thought": "one short sentence"}
Actions: goto{url}, click{x,y}, click_text{text}, click_selector{selector},
hold{x,y,seconds}, type{text}, fill{label,text}, fill_selector{selector,text},
key{key}, scroll{dy}, back, wait{seconds},
done{summary} when the goal is complete or impossible.
Rules: NEVER invent URLs, prices or facts. NEVER type into password fields
and never ask the user for a password in chat. If a login is required and
the session is not already signed in, finish with done and tell the user to
sign in once via Nova Settings -> Playwright -> "Log in once" (their
password goes straight to the browser, never through the AI)."""


@app.post("/goal")
def goal():
    """Autonomous run: LLM drives the real browser step by step.
    Body: {goal, steps?, profile?, apiKey, model?, baseUrl?}"""
    body = request.get_json(silent=True) or {}
    goal_text = body.get("goal", "")
    profile = body.get("profile") or "default"
    api_key = body.get("apiKey") or os.environ.get("LLM_API_KEY", "")
    model = body.get("model") or os.environ.get("LLM_MODEL", "openai/gpt-oss-120b")
    base_url = (body.get("baseUrl") or os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1")).rstrip("/")
    if not goal_text or not api_key:
        return jsonify({"ok": False, "error": "Missing goal or apiKey"}), 400
    try:
        from openai import OpenAI
    except ImportError:
        return jsonify({"ok": False, "error": "openai package not installed on server"}), 500
    client = OpenAI(api_key=api_key, base_url=base_url)
    steps = min(int(body.get("steps", 15)), 40)
    history = []
    summary = ""
    def snap_job(limit=6000):
        return page_snapshot(get_page(profile), limit=limit)
    def act_job(action, act_args):
        page = get_page(profile)
        do_action(page, action, act_args)
        return page.url
    with _lock:
        for step in range(1, steps + 1):
            try:
                snap = run_in_browser(snap_job)
            except Exception as ex:
                history.append({"step": step, "error": f"Browser: {ex}"})
                break
            try:
                resp = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": AGENT_SYSTEM},
                        {"role": "user", "content":
                            f"GOAL: {goal_text}\nCURRENT URL: {snap['url']}\nPAGE TEXT:\n{snap['text']}\n"
                            f"ACTIONS SO FAR: {json.dumps(history[-8:])}\nReply with the next JSON action only."},
                    ],
                    temperature=0.2, max_tokens=400,
                )
                raw = resp.choices[0].message.content or "{}"
                s, e = raw.find("{"), raw.rfind("}")
                decision = json.loads(raw[s:e + 1]) if 0 <= s < e else {}
            except Exception as ex:
                history.append({"step": step, "error": f"LLM: {ex}"})
                break
            action = decision.get("action", "")
            act_args = decision.get("args", {}) or {}
            history.append({"step": step, "action": action, "args": act_args,
                            "thought": decision.get("thought", ""), "url": snap["url"]})
            if action == "done":
                summary = act_args.get("summary", "")
                break
            try:
                run_in_browser(act_job, action, act_args)
            except Exception as ex:
                history.append({"step": step, "error": str(ex)})
            time.sleep(0.4)
        try:
            final = run_in_browser(snap_job, 2000)
        except Exception:
            final = {"url": "", "title": ""}
    return jsonify({"ok": True, "summary": summary, "history": history,
                    "url": final["url"], "title": final.get("title", ""),
                    "profile": profile})


def main():
    threading.Thread(target=_browser_worker, daemon=True).start()
    time.sleep(1.5)  # let the browser thread come up
    print(f"Nova Browser Server on 0.0.0.0:{PORT} (token {'on' if TOKEN else 'OFF — set NOVA_BROWSER_TOKEN!'}")
    print(f"Profiles dir: {PROFILES_DIR}")
    app.run(host="0.0.0.0", port=PORT, threaded=True)


if __name__ == "__main__":
    main()
