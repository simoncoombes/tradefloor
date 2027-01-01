"""Start an MCP server over stdio and use it as a client would.

    python tools/ci/mcp_start.py uvx --from dist/x.whl tradefloor-mcp-server

The arguments are the command that starts the server. The script sends the
handshake, lists the tools, opens a small market and exits 1 if any of them
fails. It uses the standard library alone, so the only packages in play are
the ones the command installs.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading

#: Seconds for the whole exchange, a first download by uvx included.
TIMEOUT = 300


def check(command: list[str]) -> str:
    """What the server said about itself, or an exception."""
    # Outside the checkout, so nothing can import the source tree.
    with tempfile.TemporaryDirectory() as elsewhere:
        server = subprocess.Popen(command, cwd=elsewhere, text=True,
                                  encoding="utf-8", stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE)
        timer = threading.Timer(TIMEOUT, server.kill)
        timer.start()
        try:
            return _talk(server)
        finally:
            timer.cancel()
            server.kill()
            server.wait()


def _talk(server: subprocess.Popen) -> str:
    def send(message: dict) -> None:
        server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        server.stdin.flush()

    def ask(number: int, method: str, params: dict) -> dict:
        send({"id": number, "method": method, "params": params})
        for line in server.stdout:
            reply = json.loads(line)
            # Notifications carry no id, and are passed over.
            if reply.get("id") == number:
                if "error" in reply:
                    raise RuntimeError(f"{method}: {reply['error']}")
                return reply["result"]
        raise RuntimeError(f"the server stopped before answering {method}")

    hello = ask(1, "initialize", {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "mcp_start", "version": "0"}})
    send({"method": "notifications/initialized"})
    tools = [t["name"] for t in ask(2, "tools/list", {})["tools"]]
    if "open_session" not in tools:
        raise RuntimeError(f"no open_session among {tools}")
    opened = ask(3, "tools/call", {
        "name": "open_session",
        "arguments": {"universe_size": 5, "seed": 7}})
    if opened.get("isError"):
        raise RuntimeError(f"open_session: {opened}")
    name = hello["serverInfo"]["name"]
    return f"{name}: {len(tools)} tools, a market opened"


if __name__ == "__main__":
    print(check(sys.argv[1:]))
