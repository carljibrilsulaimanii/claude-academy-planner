<!--
  README.md -- claude-academy-planner
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-18
  What:    A local MCP server and Claude Code skill that let Claude Code talk to
           Claude Academy's learning planner ("Chat with Claude").
  Why:     The planner only runs in the browser; this makes it a tool Claude Code can
           call while it builds an upskilling plan with you.
-->

# Claude Academy planner for Claude Code

A small local MCP server, `academy`, that lets Claude Code talk to Claude Academy's learning planner, the "Chat with Claude" page at https://academy.claude.com/plan.

You describe a goal: target role, what you already build, hours per week. The planner asks follow-up questions, then suggests a set of Academy courses and tutorials. The included Claude Code skill walks Claude through setup, testing, use and repair.

> ⚠️ **Unofficial.** This calls Academy's private web API, the same one the page uses. Anthropic doesn't document or support it for this. It can change or break without notice. Use it only with your own account.

## What you get

| Tool | What it does |
|---|---|
| `plan_chat(message, conversation, new)` | Talks to the planner and returns its reply and the suggested courses and tutorials. History is kept locally, since the planner keeps none. |
| `plan_history(conversation)` | Shows a saved conversation and its latest suggested set. |
| `academy_status()` | Shows sign-in state and token expiry. It never shows the tokens. |
| `ask_raw(body_json)` | Advanced: sends any request body (plan, quiz or visualize mode). |

## Install

1. Copy the `academy-planner` folder into `~/.claude/skills/`.
2. In Claude Code, say **"set up the Academy planner"**. The skill then:
   - builds a venv in `~/academy-bridge`;
   - installs `requirements.txt`;
   - copies `scripts/server.py` into that folder;
   - registers the server with `scripts/register.py`.
3. **Sign in.** You do this part yourself; Claude never handles the tokens:
   1. Sign in at https://academy.claude.com in Chrome.
   2. Press F12 and open **Console**.
   3. Run `copy(localStorage.getItem('academy.oauth.tokens'))`.
   4. Paste the result into Notepad and save it as `tokens.json` in the bridge folder, with "Save as type: All files".
4. Restart Claude Code. Then ask it something like: *"Plan 12 weeks of Academy courses for a GTM engineer moving into forward-deployed work, 7 hours a week."*

The server renews the access token on its own and saves the new tokens back to `tokens.json`. If your browser's Academy session later asks you to sign in again, sign in and repeat step 3.

## Files

```
academy-planner/
  SKILL.md                  setup, use and repair steps for Claude Code
  scripts/server.py         the MCP server
  scripts/register.py       adds it to ~/.claude.json
  scripts/test_bridge.py    one live test message
  scripts/check_updates.py  daily update check against this repo
requirements.txt
```

`tokens.json` and `conversations.json` hold your sign-in and your chats. `.gitignore` keeps both out of git.

Built by [Jibril Sulaiman](https://github.com/carljibrilsulaimanii).
