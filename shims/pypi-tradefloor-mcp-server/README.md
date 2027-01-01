# tradefloor-mcp-server

This package starts the MCP server for
[tradefloor](https://github.com/simoncoombes/tradefloor), an open-source
market simulator for testing AI trading agents. Simon Coombes writes and
maintains both. Installing it installs `tradefloor[mcp]`, which holds the
server and all of its code.

## Setup

With [uv](https://docs.astral.sh/uv/) installed, this adds the server to
Claude Code:

```
claude mcp add tradefloor -- uvx tradefloor-mcp-server
```

Other MCP clients take the same command as JSON:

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

The server runs on your own computer and needs no account or API key. Every
price and order in it is simulated.

## Fixed versions

A tradefloor release can change the default market model. To keep the one you
have, name its version in the command:

```
uvx --with "tradefloor==0.13.2" tradefloor-mcp-server
```

## Links

- [Setup guide for the local server](https://docs.tradefloor.dev/mcp-local.html)
- [Source code](https://github.com/simoncoombes/tradefloor)
- [Bug reports](https://github.com/simoncoombes/tradefloor/issues)

The company TradeFloor, at tradefloor.co, is a separate business with an MCP
server of its own.

Licensed under MIT or Apache-2.0, at your option.
