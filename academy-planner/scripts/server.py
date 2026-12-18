"""Claude Academy bridge: a local MCP server that talks to Claude Academy's
"Chat with Claude" learning planner (academy.claude.com/plan) through the
site's private Connect API, using your own Academy sign-in.

Unofficial: the endpoint, its message format and the sign-in flow can change
without notice. If calls start failing, re-capture them from the browser.

Auth: tokens.json in this folder holds the value of the browser's
localStorage key "academy.oauth.tokens" (accessToken, refreshToken,
expiresAt). You paste it there yourself; see README.md. The server refreshes
the access token on its own and writes the new tokens back to that file.
"""

import json
import struct
import time
import uuid
from pathlib import Path

from curl_cffi import requests
from mcp.server.mcpserver import MCPServer

HERE = Path(__file__).parent
TOKENS = HERE / "tokens.json"
STATE = HERE / "conversations.json"
BASE = "https://academy.claude.com/api"
ASK_PATH = "/anthropic.academy_assistant.api.v1alpha.AcademyAssistantService/AskAcademy"
CLIENT_ID = "83b837e7-884c-4141-884a-10ed902771c3"  # Academy's public OAuth client id
DEVICE_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, "academy-bridge-" + str(HERE)))

mcp = MCPServer("academy")


# ---------- auth ----------

def _load_tokens():
    if not TOKENS.exists():
        raise RuntimeError(
            "No tokens.json. Sign in at https://academy.claude.com, then follow README.md "
            "to copy the academy.oauth.tokens value into tokens.json."
        )
    t = json.loads(TOKENS.read_text(encoding="utf-8"))
    if not t.get("refreshToken"):
        raise RuntimeError("tokens.json has no refreshToken. Copy it again from the browser (README.md).")
    return t


def _refresh(t):
    r = requests.post(
        f"{BASE}/v1/oauth/token",
        data={"grant_type": "refresh_token", "client_id": CLIENT_ID, "refresh_token": t["refreshToken"]},
        impersonate="chrome",
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(
            f"Token refresh refused (HTTP {r.status_code}). Sign in at academy.claude.com again "
            "and copy fresh tokens into tokens.json (README.md)."
        )
    j = r.json()
    t["accessToken"] = j.get("access_token", t.get("accessToken"))
    if j.get("refresh_token"):
        t["refreshToken"] = j["refresh_token"]
    if j.get("expires_in"):
        t["expiresAt"] = int(time.time() * 1000) + int(j["expires_in"]) * 1000
    if j.get("scope"):
        t["scope"] = j["scope"]
    TOKENS.write_text(json.dumps(t, indent=2), encoding="utf-8")
    return t


def _access_token(force=False):
    t = _load_tokens()
    if force or not t.get("accessToken") or time.time() * 1000 >= t.get("expiresAt", 0) - 60_000:
        t = _refresh(t)
    return t["accessToken"]


# ---------- Connect streaming ----------

def _frame(obj):
    data = json.dumps(obj).encode("utf-8")
    return struct.pack(">BI", 0, len(data)) + data


def _parse_frames(raw):
    events, end = [], None
    i = 0
    while i + 5 <= len(raw):
        flags, n = struct.unpack(">BI", raw[i:i + 5])
        data = raw[i + 5:i + 5 + n]
        i += 5 + n
        try:
            obj = json.loads(data.decode("utf-8"))
        except Exception:
            continue
        if flags & 2:
            end = obj
        else:
            events.append(obj)
    return events, end


def _ask(body):
    for attempt in (0, 1):
        tok = _access_token(force=attempt == 1)
        r = requests.post(
            BASE + ASK_PATH,
            data=_frame(body),
            headers={
                "Content-Type": "application/connect+json",
                "Connect-Protocol-Version": "1",
                "Authorization": f"Bearer {tok}",
                "anthropic-client-platform": "web_academy",
                "anthropic-device-id": DEVICE_ID,
                "Origin": "https://academy.claude.com",
                "Referer": "https://academy.claude.com/plan",
            },
            impersonate="chrome",
            timeout=120,
        )
        if r.status_code == 401 and attempt == 0:
            continue
        if r.status_code != 200:
            raise RuntimeError(f"AskAcademy HTTP {r.status_code}: {r.text[:300]}")
        events, end = _parse_frames(r.content)
        if end and end.get("error"):
            err = end["error"]
            if err.get("code") == "unauthenticated" and attempt == 0:
                continue
            raise RuntimeError(f"AskAcademy error: {err.get('code')}: {err.get('message', '')}")
        return events
    raise RuntimeError("AskAcademy: still unauthenticated after refresh. Copy fresh tokens (README.md).")


def _collect(events):
    """Join text deltas and gather any learning items / set titles the stream returned."""
    text, items, extras = [], [], []

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("delta"), str):
                text.append(o["delta"])
            if "id" in o and "kind" in o and str(o.get("kind", "")).startswith("LEARNING_ITEM_KIND"):
                items.append({k: o.get(k) for k in ("id", "kind", "why")})
            for k, v in o.items():
                if k != "delta":
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for e in events:
        walk(e)
        keys = set(e.keys()) - {"delta", "id", "kind", "why"}
        if keys:
            extras.append({k: e[k] for k in keys})
    return "".join(text), items, extras


# ---------- local conversation state ----------

def _state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"current": None, "conversations": {}}


def _save(s):
    STATE.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------- tools ----------

@mcp.tool()
def academy_status() -> dict:
    """Show whether the bridge is signed in, when the access token expires, and which
    planner conversation is current. Never returns the tokens themselves."""
    out = {"tokens_file": TOKENS.exists()}
    if TOKENS.exists():
        t = json.loads(TOKENS.read_text(encoding="utf-8"))
        exp = t.get("expiresAt", 0) / 1000
        out.update({
            "has_refresh_token": bool(t.get("refreshToken")),
            "access_expires": time.strftime("%Y-%m-%d %H:%M", time.localtime(exp)) if exp else None,
            "scope": t.get("scope"),
        })
    s = _state()
    out["current_conversation"] = s["current"]
    out["conversations"] = {k: len(v["messages"]) for k, v in s["conversations"].items()}
    return out


@mcp.tool()
def plan_chat(message: str, conversation: str = "", new: bool = False) -> dict:
    """Send a message to Claude Academy's learning planner ("Chat with Claude" at
    academy.claude.com/plan) and return its reply plus any courses/tutorials it
    suggests. The planner is stateless on the server, so this keeps the history
    locally in conversations.json and resends it each turn.

    message: what you want to learn, or a reply to the planner's question.
    conversation: a name for the thread (default: the current one, or 'default').
    new: start the named conversation over.
    """
    s = _state()
    name = conversation or s["current"] or "default"
    if new or name not in s["conversations"]:
        s["conversations"][name] = {"messages": [], "currentSet": None}
    conv = s["conversations"][name]
    conv["messages"].append({"role": "ASK_ROLE_USER", "content": message})
    plan = {"messages": conv["messages"], "locale": "en"}
    if conv.get("currentSet"):
        plan["currentSet"] = conv["currentSet"]
    events = _ask({"messages": [], "mode": "ASK_MODE_PLAN", "plan": plan})
    text, items, extras = _collect(events)
    conv["messages"].append({"role": "ASK_ROLE_ASSISTANT", "content": text})
    if items:
        title = next((x.get("title") or (x.get("set") or {}).get("title") for x in extras
                      if isinstance(x.get("title"), str) or isinstance((x.get("set") or {}).get("title"), str)), None)
        conv["currentSet"] = {"title": title or (conv.get("currentSet") or {}).get("title") or "Plan", "items": items}
    s["current"] = name
    _save(s)
    return {
        "conversation": name,
        "reply": text,
        "suggested_items": items,
        "other_fields": extras,
        "note": "Item ids are Academy catalog ids; open academy.claude.com/plan or search the catalog for titles.",
    }


@mcp.tool()
def plan_history(conversation: str = "") -> dict:
    """Return the saved planner conversation (all turns and the latest suggested set)."""
    s = _state()
    name = conversation or s["current"] or "default"
    return {"conversation": name, **s["conversations"].get(name, {"messages": [], "currentSet": None})}


@mcp.tool()
def ask_raw(body_json: str) -> list:
    """Advanced: send any JSON body to AskAcademy and return the raw stream events.
    Known modes: ASK_MODE_PLAN (uses 'plan': {messages, locale, currentSet}),
    ASK_MODE_QUIZ, ASK_MODE_VISUALIZE. Roles: ASK_ROLE_USER / ASK_ROLE_ASSISTANT."""
    return _ask(json.loads(body_json))


if __name__ == "__main__":
    mcp.run()
