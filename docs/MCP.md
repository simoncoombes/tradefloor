# MCP server

How an MCP client starts tradefloor's server and what a session holds. The
server's tools are counted in the contents table of
[docs/API.md](https://github.com/simoncoombes/tradefloor/blob/main/docs/API.md),
and a Python client that drives it is in
[`examples/mcp-client/`](https://github.com/simoncoombes/tradefloor/tree/main/examples/mcp-client).

## Install and start

With [uv](https://docs.astral.sh/uv/) installed, one command adds the server to
Claude Code:

```
claude mcp add tradefloor -- uvx tradefloor-mcp-server
```

uv downloads
[`tradefloor-mcp-server`](https://pypi.org/project/tradefloor-mcp-server/) and the
newest tradefloor the first time the server starts. That package holds no code of
its own and starts the server in this one. To keep one tradefloor version, and with
it one default market model, name it:
`uvx --with "tradefloor==0.13.3" tradefloor-mcp-server`.

Without uv, install the extra and point Claude Code at its command:

```
pip install "tradefloor[mcp]"
claude mcp add tradefloor -- tradefloor-mcp
```

The server speaks MCP over stdio, and `tradefloor mcp` starts the same one.
Strategies, universes and scenarios are data, so a tool argument
cannot reach code. Each result carries its own caveats. A session keeps one
market in the server between calls, so an agent can place orders a step at a
time, fork the market to try two actions, and rewind. See
[the MCP page](https://docs.tradefloor.dev/mcp-local.html).

## Other MCP clients

Each client below starts the server from a JSON entry under `mcpServers`. If the
client cannot find `uvx`, use the full path that `which uvx` prints, because an
application started from the desktop does not always see your shell's `PATH`.

| client | file | from |
|---|---|---|
| Claude Desktop | `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS), `%APPDATA%\Claude\claude_desktop_config.json` (Windows), `~/.config/Claude/claude_desktop_config.json` (Linux) | [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers) |
| Grok Build (formerly Cursor) | `.cursor/mcp.json` in a project, or `~/.cursor/mcp.json` for every project | [Grok Build: MCP](https://docs.grok.com/build/agents-window/mcp) |
| VS Code (Copilot) | `.mcp.json` at the workspace root, with `"type": "stdio"` in the entry | [VS Code: MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) |

```json
{
  "mcpServers": {
    "tradefloor": {
      "command": "uvx",
      "args": ["tradefloor-mcp-server"]
    }
  }
}
```

With the pip install, `command` is the full path that `which tradefloor-mcp`
prints, and `args` is empty.

VS Code's older `.vscode/mcp.json` uses a top-level `servers` key instead of
`mcpServers`. Restart the client after editing the file.
