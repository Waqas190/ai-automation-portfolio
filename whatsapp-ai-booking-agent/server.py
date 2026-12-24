#!/usr/bin/env python3
"""Lightweight local chat widget + mock webhook endpoints (stdlib only)."""

from __future__ import annotations

import argparse
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agent import BookingAgent
from channels import MockChannelRouter

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8090

AGENT = BookingAgent()
ROUTER = MockChannelRouter(AGENT)


WIDGET_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Harbour Light Studio — Booking chat (demo)</title>
  <style>
    :root {
      --bg: #f3efe6;
      --ink: #1c2420;
      --accent: #2f6f5e;
      --panel: #fffdf8;
      --line: #d7d0c2;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
      color: var(--ink);
      background:
        radial-gradient(ellipse at top left, #e7f0ea 0%, transparent 55%),
        linear-gradient(160deg, #f7f3ea, #ebe4d6 60%, #e2ddd0);
    }
    main {
      max-width: 720px;
      margin: 0 auto;
      padding: 2.5rem 1.25rem 3rem;
    }
    h1 {
      font-size: clamp(1.8rem, 4vw, 2.6rem);
      letter-spacing: -0.02em;
      margin: 0 0 0.35rem;
    }
    .lede { margin: 0 0 1.5rem; opacity: 0.85; max-width: 38rem; }
    #transcript {
      background: var(--panel);
      border: 1px solid var(--line);
      min-height: 320px;
      max-height: 55vh;
      overflow: auto;
      padding: 1rem 1.1rem;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
    }
    .bubble {
      max-width: 85%;
      padding: 0.65rem 0.85rem;
      line-height: 1.45;
      white-space: pre-wrap;
    }
    .bubble.user {
      align-self: flex-end;
      background: #dfece6;
    }
    .bubble.assistant {
      align-self: flex-start;
      background: #f6f1e7;
      border: 1px solid var(--line);
    }
    form {
      display: flex;
      gap: 0.6rem;
      margin-top: 0.9rem;
    }
    input[type="text"] {
      flex: 1;
      padding: 0.75rem 0.85rem;
      border: 1px solid var(--line);
      background: var(--panel);
      font: inherit;
    }
    button {
      border: 0;
      background: var(--accent);
      color: #f7fff9;
      padding: 0.75rem 1.1rem;
      font: inherit;
      cursor: pointer;
    }
    button:hover { filter: brightness(1.05); }
    .hint { margin-top: 0.75rem; font-size: 0.92rem; opacity: 0.75; }
  </style>
</head>
<body>
  <main>
    <h1>Harbour Light Studio</h1>
    <p class="lede">Offline booking chat demo. Ask about hours, prices, or book a class. No API keys required.</p>
    <div id="transcript" aria-live="polite"></div>
    <form id="chat-form">
      <input id="message" type="text" autocomplete="off" placeholder="Type a message…" required />
      <button type="submit">Send</button>
    </form>
    <p class="hint">Try: “What are your hours?”, “Book an intro wheel class”, or “I need to speak to a manager”.</p>
  </main>
  <script>
    const transcript = document.getElementById("transcript");
    const form = document.getElementById("chat-form");
    const input = document.getElementById("message");
    const sender = "web_" + Math.random().toString(36).slice(2, 8);

    function addBubble(role, text) {
      const el = document.createElement("div");
      el.className = "bubble " + role;
      el.textContent = text;
      transcript.appendChild(el);
      transcript.scrollTop = transcript.scrollHeight;
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      addBubble("user", text);
      input.value = "";
      const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, sender, name: "Web Guest" }),
      });
      const data = await response.json();
      addBubble("assistant", data.reply || data.error || "No reply");
    });
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "BookingAgentDemo/1.0"

    def log_message(self, fmt: str, *args) -> None:
        # Keep local demo quiet-ish but still visible.
        print("%s - %s" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html", "/chat-widget.html"):
            STATIC.mkdir(parents=True, exist_ok=True)
            widget = STATIC / "chat-widget.html"
            if not widget.is_file():
                widget.write_text(WIDGET_HTML, encoding="utf-8")
            body = widget.read_bytes()
            self._send(200, body, "text/html; charset=utf-8")
            return
        if path == "/health":
            payload = {
                "ok": True,
                "mode": "offline_mock",
                "business": AGENT.business.get("name"),
                "open_slots": len(AGENT.available_slots()),
                "bookings": len(AGENT.bookings),
            }
            body = json.dumps(payload).encode("utf-8")
            self._send(200, body, "application/json")
            return
        self._send(404, b'{"error":"not found"}', "application/json")

    def do_POST(self) -> None:  # noqa: N802
        path = urllib.parse.urlparse(self.path).path
        try:
            payload = self._read_json()
        except json.JSONDecodeError:
            self._send(400, b'{"ok":false,"error":"invalid json"}', "application/json")
            return

        try:
            if path == "/chat":
                reply = AGENT.handle(
                    str(payload.get("message") or payload.get("text") or ""),
                    channel="web",
                    sender=str(payload.get("sender") or "web_guest"),
                    name=str(payload.get("name") or ""),
                )
                body = json.dumps(
                    {
                        "ok": True,
                        "reply": reply.text,
                        "intent": reply.intent,
                        "handoff": reply.handoff,
                        "booking_id": reply.booking_id,
                    }
                ).encode("utf-8")
                self._send(200, body, "application/json")
                return
            if path == "/webhook/whatsapp":
                result = ROUTER.handle_whatsapp(payload)
                self._send(200, json.dumps(result).encode("utf-8"), "application/json")
                return
            if path == "/webhook/telegram":
                result = ROUTER.handle_telegram(payload)
                self._send(200, json.dumps(result).encode("utf-8"), "application/json")
                return
        except ValueError as exc:
            self._send(
                400,
                json.dumps({"ok": False, "error": str(exc)}).encode("utf-8"),
                "application/json",
            )
            return
        except Exception as exc:  # pragma: no cover - defensive
            self._send(
                500,
                json.dumps({"ok": False, "error": str(exc)}).encode("utf-8"),
                "application/json",
            )
            return

        self._send(404, b'{"error":"not found"}', "application/json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local booking-agent chat server")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    STATIC.mkdir(parents=True, exist_ok=True)
    widget = STATIC / "chat-widget.html"
    if not widget.is_file():
        widget.write_text(WIDGET_HTML, encoding="utf-8")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Booking chat demo on http://{args.host}:{args.port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
