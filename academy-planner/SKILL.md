---
name: academy-planner
description: Set up, use or repair the Claude Academy planner bridge, a local MCP server ("academy") that lets Claude Code talk to Claude Academy's learning planner ("Chat with Claude" at academy.claude.com/plan) through the site's private API, using the person's own Academy sign-in. Use whenever the person wants an upskilling or learning plan from Claude Academy, asks which Anthropic Academy courses or tutorials to take, wants to "discuss upskilling with the Academy chat", says the academy tools are missing or report a sign-in or token error, or wants this set up on a new computer. Not for anthropic.skilljar.com courses themselves, certification exams, or the Anthropic API.
---

# Claude Academy planner bridge

Claude Academy's "Chat with Claude" page (https://academy.claude.com/plan) asks what
you want to do with Claude, asks a few follow-up questions, then suggests a set of
courses and tutorials. This skill runs that planner from Claude Code through a small
local MCP server.

It's **unofficial**: it calls Academy's private web API, the one the page itself uses.
That can change or break without notice. Tell the person once before building it, and
use it only with their own account.

Install location: ask, or default to `~/academy-bridge` (BRIDGE below). Keep it out of
synced folders. On macOS/Linux the venv Python is `BRIDGE/.venv/bin/python` instead of
`BRIDGE/.venv/Scripts/python.exe`.

## Check for updates first

Before the first use of this skill each day, run its update check from this skill's folder
(`py` or `python3` if `python` isn't found):

```
python scripts/check_updates.py
```

It compares this folder with its GitHub copy, [`carljibrilsulaimanii/claude-academy-planner`, folder `academy-planner`](https://github.com/carljibrilsulaimanii/claude-academy-planner/tree/main/academy-planner), at most once a day
(later runs repeat that day's result), and prints one line. Act on its first words:

| It says | Do |
|---|---|
| `UP TO DATE`, `CHECKED TODAY` | Carry on. |
| `UPDATE AVAILABLE` | Tell the person what changed. With their yes, run `python scripts/check_updates.py --update`: it backs the folder up to `~/.claude/skill-backups`, copies in GitHub's changed and new files, and keeps personal files. |
| `LOCAL CHANGES`, `DIFFERENT` | This copy has changes GitHub doesn't. Say so; if the person maintains the repo, offer to push them. |
| `CANNOT CHECK` | Say the skill may not be current, then carry on. |

## Hard rule: the tokens are the person's to handle

Academy keeps its sign-in in the browser's localStorage under `academy.oauth.tokens`
(an access token, a refresh token and an expiry). Together they amount to the person's
Academy sign-in. Claude **never** reads them out of the browser, prints them, or types
them into a file. The person copies them; the server reads `BRIDGE/tokens.json`.

- When testing, print only `academy_status()`, which reports whether the file exists,
  whether there's a refresh token, and the expiry time. It never shows token values.
- Don't hook the page's `fetch`, and don't read request headers in the browser. They
  carry the bearer token, and a capture would put it in the transcript. If you ever
  need to re-capture the request format, redact `Authorization` before printing
  anything.

## Step 1. Build the server (Claude does this)

1. Create BRIDGE and a venv: `python -m venv BRIDGE/.venv`.
2. Install the dependencies: `BRIDGE/.venv/Scripts/python.exe -m pip install "mcp[cli]>=2" "curl_cffi>=0.17"`.
3. Copy `scripts/server.py` into BRIDGE.
4. Register it: `python scripts/register.py BRIDGE`. This adds a user-scope `academy`
   server to `~/.claude.json` and backs up the old file first.

## Step 2. Sign-in tokens (the person does this)

Give these steps word for word:

1. Sign in at https://academy.claude.com in Chrome.
2. Press F12 and open **Console**. If Chrome blocks pasting, type `allow pasting` and
   press Enter.
3. Run `copy(localStorage.getItem('academy.oauth.tokens'))`. This copies the tokens to
   the clipboard.
4. Open Notepad, paste, then choose **File → Save As**. Go to BRIDGE, set "Save as type"
   to **All files (\*.\*)**, and save it as `tokens.json`. Without "All files", Notepad
   adds `.txt`.

Then check `BRIDGE/tokens.json` exists. If it doesn't, look for `tokens.json.txt`.

## Step 3. Test, then restart

Run `BRIDGE/.venv/Scripts/python.exe scripts/test_bridge.py BRIDGE`. A planner reply
and a few suggested items mean it works. Then the person restarts Claude so the
`academy` tools load.

## Using it

| Tool | Use |
|---|---|
| `plan_chat(message, conversation, new)` | Talk to the planner. Open with the goal, role, hours per week and number of weeks. Answer its follow-up questions in later turns. The planner keeps no history on its side, so the server stores each conversation in `BRIDGE/conversations.json` and resends it every turn. Use `new=True` to start over. |
| `plan_history(conversation)` | Show a saved conversation and its latest suggested set. |
| `academy_status()` | Show sign-in state and token expiry. |
| `ask_raw(body_json)` | Advanced: send any request body (`ASK_MODE_PLAN`, `ASK_MODE_QUIZ`, `ASK_MODE_VISUALIZE`). |

Good practice when building an upskilling plan:

- **Lead with context:** the target roles, what the person already builds, which gaps
  to close, and the time budget. The planner skips intro material when it hears that
  the person already ships the thing.
- **Ask for the full horizon:** say "extend to the full N weeks" when it returns only a
  first stretch.
- **Item ids aren't titles:** suggested items come back as Academy catalog ids with a
  "why" line. Get titles from the reply text, or open https://academy.claude.com/plan.
  To save a set to the person's Academy journey, they click "Save to your journey" on
  that page, so offer it to them.
- **Certifications:** the planner's catalog doesn't cover certifications such as
  Claude Certified Architect, which live on https://anthropic.skilljar.com. Say so, and
  point to that page instead.

## Repair

| Symptom | Fix |
|---|---|
| "No tokens.json" | Do step 2. |
| "Token refresh refused" or "unauthenticated" | The refresh token was used up or revoked. Signing in again in Chrome replaces it. Repeat step 2. |
| Chrome's Academy session asks you to sign in again | A server refresh can retire the browser's refresh token. Sign in, then repeat step 2 so both share the new tokens. |
| HTTP 4xx, or replies with no text | The API changed. Open the plan page, send a message, and check the network request to `AcademyAssistantService/AskAcademy`. Redact the Authorization header before printing anything. Then update `server.py`. |

## How it works

- **Endpoint:** `POST https://academy.claude.com/api/anthropic.academy_assistant.api.v1alpha.AcademyAssistantService/AskAcademy`.
- **Protocol:** Connect streaming with `Content-Type: application/connect+json`. Each frame is a 1-byte flag and a 4-byte length, then JSON.
- **Request body:** `{"messages": [], "mode": "ASK_MODE_PLAN", "plan": {"messages": [{"role": "ASK_ROLE_USER" | "ASK_ROLE_ASSISTANT", "content": "..."}], "locale": "en", "currentSet": {"title": "...", "items": [{"id", "why", "kind"}]}}}`.
- **Response frames:** text deltas `{"delta": "..."}`, a suggested set `{"set": {"title", "items": [...]}}`, and an end frame with flag 2.
- **Auth:** `Authorization: Bearer <accessToken>`. Refresh with `POST https://academy.claude.com/api/v1/oauth/token`, form `grant_type=refresh_token`, `client_id` (Academy's public client id, in `server.py`), and `refresh_token`. The server writes the new tokens back to `tokens.json`.
