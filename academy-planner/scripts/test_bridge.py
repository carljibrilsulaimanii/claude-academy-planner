"""Smoke test for the Academy planner bridge. Prints sign-in state and one planner
reply. Never prints the tokens.
Usage: <BRIDGE>/.venv/Scripts/python.exe test_bridge.py <BRIDGE folder>"""
import json, sys
from pathlib import Path

bridge = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
sys.path.insert(0, str(bridge))
import server  # noqa: E402

print("status:", server.academy_status())
r = server.plan_chat("I want to learn to write evals for my Claude prompts. About 1 hour this week.",
                     conversation="smoke-test", new=True)
print("reply:", r["reply"][:400])
print("items:", json.dumps(r["suggested_items"], indent=1)[:800])
