"""Webhook handler for Vapi / Retell tool calls into the booking engine."""

from __future__ import annotations

import hmac
import json
import os
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import urlparse

from calendar_store import build_calendar_from_env
from receptionist import ReceptionistEngine, load_business, tool_definitions
from textback import MissedCallTextBack
from messaging import TwilioAdapter


@dataclass
class VoiceApp:
    engine: ReceptionistEngine
    textback: MissedCallTextBack
    webhook_secret: str = ""

    def dispatch_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "start_call":
            result = self.engine.start_call(args.get("call_id"))
            return result.to_dict()
        if name == "handle_utterance":
            result = self.engine.handle(args["call_id"], args.get("text", ""))
            return result.to_dict()
        if name == "list_open_slots":
            limit = int(args.get("limit") or 5)
            slots = [s.to_dict() for s in self.engine.calendar.list_open_slots(limit=limit)]
            return {"slots": slots}
        if name == "get_call_summary":
            return {"summary": self.engine.owner_summary(args["call_id"])}
        if name == "missed_call_textback":
            result = self.textback.handle_missed_call(
                phone=args.get("phone", ""),
                call_id=args.get("call_id", "missed"),
                channel=args.get("channel") or "sms",
            )
            return result.to_dict()
        return {"error": f"Unknown tool: {name}"}

    def handle_platform_payload(self, platform: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Normalise Vapi and Retell tool-call webhook shapes."""
        platform = (platform or "vapi").lower()
        if platform == "vapi":
            # Vapi tool-calls webhook: message.toolCalls[].function
            message = payload.get("message") or payload
            tool_calls = message.get("toolCalls") or message.get("toolCallList") or []
            if not tool_calls and message.get("type") == "tool-calls":
                tool_calls = message.get("toolWithToolCallList") or []
            results = []
            for call in tool_calls:
                fn = call.get("function") or call.get("toolCall", {}).get("function") or {}
                name = fn.get("name") or call.get("name")
                raw_args = fn.get("arguments") or call.get("arguments") or {}
                if isinstance(raw_args, str):
                    try:
                        raw_args = json.loads(raw_args)
                    except json.JSONDecodeError:
                        raw_args = {"text": raw_args}
                tool_call_id = call.get("id") or call.get("toolCallId") or name
                results.append(
                    {
                        "toolCallId": tool_call_id,
                        "result": self.dispatch_tool(name, raw_args or {}),
                    }
                )
            # Also accept a simple direct tool invoke for tests / custom servers.
            if not results and payload.get("tool"):
                results.append(
                    {
                        "toolCallId": payload.get("tool"),
                        "result": self.dispatch_tool(payload["tool"], payload.get("arguments") or {}),
                    }
                )
            return {"results": results}

        if platform == "retell":
            name = payload.get("name") or payload.get("function_name") or payload.get("tool")
            args = payload.get("args") or payload.get("arguments") or {}
            call = payload.get("call") or {}
            if "call_id" not in args and call.get("call_id"):
                args = dict(args)
                args["call_id"] = call["call_id"]
            return {"result": self.dispatch_tool(name, args)}

        return {"error": f"Unsupported platform: {platform}"}


def build_app() -> VoiceApp:
    business = load_business()
    engine = ReceptionistEngine(business=business, calendar=build_calendar_from_env())
    textback = MissedCallTextBack(business=business, messenger=TwilioAdapter())
    return VoiceApp(
        engine=engine,
        textback=textback,
        webhook_secret=os.getenv("VOICE_WEBHOOK_SECRET", ""),
    )


def verify_secret(header_value: str | None, expected: str) -> bool:
    if not expected:
        return True
    if not header_value:
        return False
    return hmac.compare_digest(header_value.strip(), expected)


class VoiceWebhookHandler(BaseHTTPRequestHandler):
    app: VoiceApp = None  # type: ignore[assignment]

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in {"/", "/health"}:
            self._send(200, {"ok": True, "tools": [t["name"] for t in tool_definitions()]})
            return
        if path == "/tools":
            self._send(200, {"tools": tool_definitions()})
            return
        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        secret = self.headers.get("X-Webhook-Secret") or self.headers.get("Authorization", "").removeprefix(
            "Bearer "
        )
        if not verify_secret(secret, self.app.webhook_secret):
            self._send(401, {"error": "unauthorized"})
            return
        payload = self._read_json()
        if path in {"/webhook/vapi", "/vapi"}:
            self._send(200, self.app.handle_platform_payload("vapi", payload))
            return
        if path in {"/webhook/retell", "/retell"}:
            self._send(200, self.app.handle_platform_payload("retell", payload))
            return
        if path == "/tool":
            name = payload.get("tool") or payload.get("name")
            args = payload.get("arguments") or payload.get("args") or {}
            self._send(200, self.app.dispatch_tool(name, args))
            return
        self._send(404, {"error": "not found"})


def serve(host: str = "127.0.0.1", port: int = 8091) -> None:
    app = build_app()
    VoiceWebhookHandler.app = app
    server = HTTPServer((host, port), VoiceWebhookHandler)
    print(f"Voice webhook listening on http://{host}:{port}/health")
    server.serve_forever()


if __name__ == "__main__":
    serve()
