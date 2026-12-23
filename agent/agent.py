#!/usr/bin/env python3
"""
Nova Agent — a REAL autonomous browser (clicks, holds, types, scrolls).

This is the part GitHub Pages CANNOT do. GitHub Pages is just static files —
no server, no RAM, no browser. This script runs on a free cloud VM with its
own RAM/CPU and drives a real Chromium browser with Playwright, while an LLM
(your free Groq/Gemini key) decides the next action from a screenshot + page text.

Run it FREE on any of these (pick one, see README "Level 3"):
  - Oracle Cloud Always Free VM (best: persistent, 1-4 GB RAM, no card needed in many regions)
  - GitHub Actions (free minutes, ephemeral — good for one-off runs, see ../.github/workflows/agent-run.yml)
  - Google Colab free tier (quick test only)
  - Your own PC/phone via Termux (slow, but works)

Setup on the VM:
  pip install playwright openai
  playwright install chromium
  export LLM_API_KEY="your-free-groq-key"        # console.groq.com
  export LLM_BASE_URL="https://api.groq.com/openai/v1"
  export LLM_MODEL="llama-3.3-70b-versatile"
  python agent.py "Search for cheap flights Delhi to Goa under 6000 and list the best 3"

Controls: it prints every action it takes. Ctrl+C stops it.
Safety: it only browses public pages. Never give it passwords/payment details.
"""

import argparse
import base64
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

try:
    from openai import OpenAI
except ImportError:
    print("Run: pip install openai playwright && playwright install chromium")
    sys.exit(1)

API_KEY = os.environ.get("LLM_API_KEY", "")
BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1")
MODEL = os.environ.get("LLM_MODEL", "llama-3.3-70b-versatile")

if not API_KEY:
    print("ERROR: set LLM_API_KEY first (free key: console.groq.com -> API Keys)")
    sys.exit(1)

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

SYSTEM = """You are a browser-control agent. You see a screenshot and the page text.
Reply with ONLY a JSON object, no other text:
{"action": "...", "args": {...}, "thought": "one short sentence"}

Actions:
- {"action":"goto","args":{"url":"https://..."}}
- {"action":"click","args":{"x":500,"y":300}}          coordinates in a 1280x800 viewport
- {"action":"click_text","args":{"text":"Sign in"}}    click first visible element containing text
- {"action":"hold","args":{"x":640,"y":400,"seconds":2}}  press-and-hold (for sliders / long-press / captcha-style holds)
- {"action":"type","args":{"text":"hello"}}            type into the focused field
- {"action":"key","args":{"key":"Enter"}}
- {"action":"scroll","args":{"dy":600}}
- {"action":"back"}
- {"action":"done","args":{"summary":"final answer to the user with sources"}}
Rule: NEVER invent URLs or prices. Verify on the page. Max steps apply."""


def page_text(page, limit=6000):
    try:
        return page.evaluate(
            "() => document.body ? document.body.innerText.slice(0, %d) : ''" % limit
        )
    except Exception:
        return ""


def screenshot_b64(page):
    shot = page.screenshot(type="png")
    return base64.b64encode(shot).decode()


def do_action(page, action, args):
    if action == "goto":
        page.goto(args["url"], wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(1200)
    elif action == "click":
        page.mouse.click(float(args.get("x", 640)), float(args.get("y", 400)))
        page.wait_for_timeout(900)
    elif action == "click_text":
        page.get_by_text(args["text"], exact=False).first.click(timeout=8000)
        page.wait_for_timeout(900)
    elif action == "hold":
        x, y = float(args.get("x", 640)), float(args.get("y", 400))
        secs = float(args.get("seconds", 2))
        page.mouse.move(x, y)
        page.mouse.down()
        page.wait_for_timeout(int(secs * 1000))
        page.mouse.up()
        page.wait_for_timeout(900)
    elif action == "type":
        page.keyboard.type(str(args.get("text", "")), delay=40)
    elif action == "key":
        page.keyboard.press(str(args.get("key", "Enter")))
        page.wait_for_timeout(700)
    elif action == "scroll":
        page.mouse.wheel(0, int(args.get("dy", 600)))
        page.wait_for_timeout(700)
    elif action == "back":
        page.go_back()
        page.wait_for_timeout(900)
    else:
        raise ValueError(f"Unknown action: {action}")


def ask_llm(goal, url, text, img_b64, history):
    user = [
        {"type": "text", "text":
            f"GOAL: {goal}\nCURRENT URL: {url}\nPAGE TEXT:\n{text}\n"
            f"ACTIONS SO FAR: {json.dumps(history[-8:])}\n"
            "Reply with the next JSON action only."},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
    ]
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        temperature=0.2,
        max_tokens=400,
    )
    raw = resp.choices[0].message.content or "{}"
    start, end = raw.find("{"), raw.rfind("}")
    return json.loads(raw[start:end + 1]) if start >= 0 and end > start else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("goal", help='e.g. "Find the price of iPhone 15 on example.com"')
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--headful", action="store_true", help="show the browser window (local PC only)")
    ap.add_argument("--out", default="agent_result.txt")
    args = ap.parse_args()

    history = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not args.headful)
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto("about:blank")

        for step in range(1, args.steps + 1):
            try:
                decision = ask_llm(args.goal, page.url, page_text(page), screenshot_b64(page), history)
            except Exception as e:
                print(f"[{step}] LLM error: {e}")
                break

            action = decision.get("action", "")
            act_args = decision.get("args", {}) or {}
            thought = decision.get("thought", "")
            print(f"[{step}] {action} {act_args} — {thought}")
            history.append({"step": step, "action": action, "args": act_args, "url": page.url})

            if action == "done":
                summary = act_args.get("summary", "")
                print("\n=== FINAL ANSWER ===\n" + summary)
                with open(args.out, "w", encoding="utf-8") as f:
                    f.write(summary + "\n\nHistory:\n" + json.dumps(history, indent=2))
                break

            try:
                do_action(page, action, act_args)
            except Exception as e:
                print(f"[{step}] action failed: {e}")
                history.append({"error": str(e)})
            time.sleep(0.5)

        browser.close()
    print(f"Done. Result saved to {args.out}")


if __name__ == "__main__":
    main()
