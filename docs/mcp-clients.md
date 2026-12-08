# MCP clients

Tribunal exposes four tools over stdio: `submit`, `verdict`, `verify` and `replay`.

The server has been checked end to end over stdio with the MCP Python SDK's client, using
`scripts/mcp_smoke.py`. No agent has used it yet, and the client configurations below follow each
client's documented format and have not been tested.

Install the repository once and keep a `.env` with your model settings in it:

```
git clone https://github.com/KaparthyReddy/tribunal.git
cd tribunal
cp .env.example .env
uv sync
```

Replace `/ABSOLUTE/PATH/TO/tribunal` below with the real path.

## Smoke test

```
uv run python scripts/mcp_smoke.py
```

It starts `tribunal mcp` as a subprocess, builds a throwaway repository with a seeded regression,
and calls all four tools. It needs Docker and a working model (Ollama by default) and takes about a
minute. The exit code is 0 when every check passes.

## Claude Code

```
claude mcp add tribunal -- uv run --directory /ABSOLUTE/PATH/TO/tribunal tribunal mcp
```

## Cursor

`.cursor/mcp.json`

```json
{
  "mcpServers": {
    "tribunal": {
      "command": "uv",
      "args": ["run", "--directory", "/ABSOLUTE/PATH/TO/tribunal", "tribunal", "mcp"]
    }
  }
}
```

## Codex

`~/.codex/config.toml`

```toml
[mcp_servers.tribunal]
command = "uv"
args = ["run", "--directory", "/ABSOLUTE/PATH/TO/tribunal", "tribunal", "mcp"]
```
## Tool annotations

Every tool declares all four MCP hints, so clients can decide what to ask before running it.

| Tool | Read only | Destructive | Idempotent | Open world |
| --- | --- | --- | --- | --- |
| `submit` | no | no | no | yes |
| `verdict` | yes | no | yes | no |
| `verify` | yes | no | yes | no |
| `replay` | no | no | yes | yes |

`submit` and `replay` run commands in a Docker container, and may pull a sandbox image. `submit` may
also call a remote model if one is configured. That is why they are open world and not read only.
Neither modifies the repository under review. `submit` records a new submission and receipt on every
call, so repeating it is not idempotent. `replay` writes nothing durable.

## Using it

Ask the agent to verify its own work before it reports done:

> Commit your changes, then call tribunal `submit` with this repository path, base `main`,
> head `HEAD`, the PR title and description, and the test command. Treat `fail` as blocking.

`submit` blocks until the verdict is ready and returns the verdict, findings, claim statuses
and a receipt id. `verify` checks that a receipt was not altered and was signed by this server.
`replay` re-runs every sandboxed command in a receipt at its exact commit and reports whether
the outcomes reproduce.

To restrict which repositories the server may read, set `TRIBUNAL_ALLOWED_REPO_ROOTS` in `.env`
to a JSON list, for example `["/Users/you/code"]`.
