"""Local frontend server and short-lived LiveKit token issuer.

Permanent LiveKit credentials stay on this backend. The browser receives only a
room-scoped participant token and the public LiveKit WebSocket URL.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from datetime import timedelta
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from dotenv import load_dotenv
from livekit import api


load_dotenv()

ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"
ROOM_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,64}$")
AGENT_NAME = "urdu-english-tutor"


def issue_token(room: str, identity: str) -> str:
    access_token = (
        api.AccessToken(os.environ["LIVEKIT_API_KEY"], os.environ["LIVEKIT_API_SECRET"])
        .with_identity(identity)
        .with_name("Learner")
        .with_ttl(timedelta(minutes=30))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=True,
            )
        )
    )
    return access_token.to_jwt()


async def dispatch_agent(room: str) -> None:
    async with api.LiveKitAPI(
        os.environ["LIVEKIT_URL"],
        os.environ["LIVEKIT_API_KEY"],
        os.environ["LIVEKIT_API_SECRET"],
    ) as livekit_api:
        await livekit_api.agent_dispatch.create_dispatch(
            api.CreateAgentDispatchRequest(agent_name=AGENT_NAME, room=room)
        )


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/token":
            self._token_response(parse_qs(parsed.query))
            return
        if parsed.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def _token_response(self, query: dict[str, list[str]]) -> None:
        room = query.get("room", [""])[0]
        identity = query.get("identity", [f"learner-{uuid4().hex[:8]}"])[0]
        if not ROOM_PATTERN.fullmatch(room) or not re.fullmatch(r"^[A-Za-z0-9_-]{3,64}$", identity):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "Invalid room or identity."})
            return

        try:
            token = issue_token(room, identity)
            asyncio.run(dispatch_agent(room))
        except Exception as exc:
            print(f"Token error: {exc}")
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Unable to start the session."})
            return

        self._json(
            HTTPStatus.OK,
            {"token": token, "url": os.environ["LIVEKIT_URL"], "room": room},
        )

    def _json(self, status: HTTPStatus, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        print(f"[WEB] {self.address_string()} - {format % args}")


def main() -> None:
    missing = [name for name in ("LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET") if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Missing LiveKit environment variables: {', '.join(missing)}")

    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Situational English Coach: http://localhost:8000")
    print("LiveKit credentials loaded from .env (values are not displayed).")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nFrontend server stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
