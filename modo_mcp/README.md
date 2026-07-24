# Modo Graph MCP

An experimental, read-only-first MCP server for understanding Modo scenes as
dependency graphs. It classifies assembly inputs, controls, source geometry,
skeleton/guide geometry, intermediate geometry, and terminal outputs while
returning the evidence behind each classification.

## Supported execution modes

### Headless

The MCP starts `modo_cl.exe`, opens the requested `.lxo` or `.lxp`, runs the
read-only snapshot probe, and exits without saving.

Use `mode="headless"` and supply an absolute `scene_path`.

### Live GUI

Start Modo with:

```bat
launch_live_modo.cmd
```

This enables Modo's built-in raw command socket on loopback port `12357`.
The MCP asks the active GUI session to run the same read-only snapshot probe,
so unsaved scene state can be inspected.

The raw command port has no authentication. Keep it bound to the local machine
and do not expose port `12357` through a firewall or router.

## MCP tools

- `modo_status`
- `get_scene_inventory`
- `classify_geometry_roles`
- `analyze_assembly`
- `trace_item`

No mutation or arbitrary-code MCP tools are enabled in version 0.1.0.

## Install

From this directory:

```powershell
uv sync
uv run modo-mcp
```

Client configuration:

```json
{
  "mcpServers": {
    "modo": {
      "command": "uv",
      "args": [
        "--directory",
        "D:\\Documents\\GitHub\\shantypunk\\modo_mcp",
        "run",
        "modo-mcp"
      ]
    }
  }
}
```

Environment overrides:

- `MODO_CL_PATH`
- `MODO_LIVE_HOST`
- `MODO_LIVE_PORT`

## Classification limits

Classification is evidence-based but heuristic. Modo graph connectivity,
assembly boundaries, item type, visibility, terminal position, and naming are
combined into role scores. `unknown` is returned when evidence is insufficient.

The initial probe reads the channel-link graph and hierarchy. Some proprietary
kit graphs may not expose their semantic connections through the standard
channel graph; these are reported as warnings rather than guessed.

