"""Minimal local MCP App, using newline-delimited JSON-RPC over the plugin's stdio."""

import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from control import ACTIONS, control, language
from engine import GROUPS, LABELS, translate


def t(text):
    return translate(text, language())


URI = "ui://mira-paw/controls.html"
MIME = "text/html;profile=mcp-app"


def tools():
    title = t("Mira · 猫爪")
    return [
        {
            "name": "mira_open",
            "title": title,
            "description": "Show the local Mira companion and its control panel.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "_meta": {
                "ui": {"resourceUri": URI, "visibility": ["app"]},
                "com.google.antigravity/ui": {
                    "entrypoints": [
                        {"type": "global", "title": title},
                        {"type": "aux_pane", "title": title},
                    ]
                },
            },
        },
        {
            "name": "mira_control",
            "description": "Control only the local Mira window and its animation preview.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": list(ACTIONS)},
                    "shown": {"type": "string"},
                    "value": {"anyOf": [{"type": "integer"}, {"type": "string"}]},
                },
                "required": ["action"],
                "additionalProperties": False,
            },
            "_meta": {"ui": {"visibility": ["app"]}},
        },
    ]


def clip(state):
    if state not in LABELS:
        raise ValueError
    data = (HERE.parent / "assets" / "states" / (state + ".webp")).read_bytes()
    return "data:image/webp;base64," + base64.b64encode(data).decode()


def page():
    source = (HERE / "panel.html").read_text("utf-8")
    art = {"idle": clip("idle")}
    return (
        source.replace("__ART__", json.dumps(art))
        .replace("__LANG__", json.dumps(language()))
        .replace("__EN__", json.dumps({v: translate(v, "en") for v in [*LABELS.values(), *GROUPS]}))
        .replace("__LABELS__", json.dumps(LABELS))
        .replace("__GROUPS__", json.dumps(GROUPS))
    )


def dispatch(method, params):
    if method == "initialize":
        return {
            "protocolVersion": params.get("protocolVersion", "2025-11-25"),
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "mira-paw", "version": "1.2.1", "title": t("Mira · 猫爪")},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": tools()}
    if method == "resources/list":
        return {"resources": [{"uri": URI, "name": t("Mira · 猫爪"), "mimeType": MIME}]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "prompts/list":
        return {"prompts": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError
        return {"contents": [{"uri": URI, "mimeType": MIME, "text": page()}]}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments", {})
        try:
            if not isinstance(args, dict):
                raise ValueError
            if name == "mira_open" and not args:
                result = control("show")
            elif name == "mira_control":
                payload = dict(args)
                shown = payload.pop("shown", None)
                result = control(**payload)
                # Send a whitelisted preview only on changes requested by the view.
                state = result.get("state", "idle") if result.get("visible") else "tea"
                if isinstance(shown, str) and shown != state and state in LABELS:
                    result["art"] = clip(state)
            else:
                raise ValueError
            desc = result.get("caption") or t("Mira 未启动")
            return {"content": [{"type": "text", "text": desc}], "structuredContent": result}
        except (TypeError, ValueError, OSError, RuntimeError):
            return {
                "isError": True,
                "content": [
                    {"type": "text", "text": t("未能联系 Mira，请用安装包里的 Open-Mira 启动浮窗。")}
                ],
            }
    raise LookupError


def main():
    for line in sys.stdin.buffer:
        response = {"jsonrpc": "2.0", "id": None}
        try:
            req = json.loads(line)
            if not isinstance(req, dict):
                raise ValueError
            if "id" not in req:
                continue
            response["id"] = req["id"]
            params = req.get("params", {})
            if not isinstance(params, dict):
                raise ValueError
            response["result"] = dispatch(req["method"], params)
        except json.JSONDecodeError:
            response["error"] = {"code": -32700, "message": "Parse error"}
        except LookupError:
            response["error"] = {"code": -32601, "message": "Unknown method"}
        except (TypeError, ValueError):
            response["error"] = {"code": -32602, "message": "Invalid parameters"}
        except Exception:
            response["error"] = {"code": -32603, "message": "Mira is unavailable"}
        sys.stdout.buffer.write(
            json.dumps(response, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"
        )
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
