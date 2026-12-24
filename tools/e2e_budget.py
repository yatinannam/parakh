"""Decide whether the Groq daily request budget covers the e2e smoke plan.

Usage: python -m tools.e2e_budget SCENARIO... --presets N
Makes one 1-token chat request ("ping", synthetic) to the clinic agent's model and reads
x-ratelimit-remaining-requests (requests per day). Prints "remaining <r>, needed <n>".
Exit 0 go, 3 skip (budget low), 2 error. The key is never printed.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import httpx
import yaml

from parakh.budget.estimate import estimate
from parakh.budget.guard import remote_call
from parakh.env import load_env
from parakh.scenario.model import load_scenario

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
CONFIG = Path("agents/clinic_agent/config.yaml")
HEADER = "x-ratelimit-remaining-requests"
# No extra headroom. The estimate already overcounts (3 requests per caller turn): the 37
# completed M5 runs used 6 to 12 requests each, 7.5 on average, against an estimate of 13.
# And 3 times the smoke plan's 52 would be 156, more than the 100 requests a day Groq allows,
# so the job could never run.
SAFETY_FACTOR = 1


def _model() -> str:
    return str(yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["llm_model"])


def main(argv: list[str] | None = None, transport: httpx.BaseTransport | None = None) -> int:
    parser = argparse.ArgumentParser(prog="e2e_budget", description=__doc__)
    parser.add_argument("scenarios", nargs="+", type=Path)
    parser.add_argument("--presets", type=int, default=1)
    parser.add_argument("--groq-url", default=GROQ_CHAT_URL)
    args = parser.parse_args(argv)
    load_env()
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        print("error: GROQ_API_KEY is not set", file=sys.stderr)
        return 2
    try:
        scenarios = [load_scenario(p) for p in args.scenarios]
        needed = SAFETY_FACTOR * estimate(scenarios, presets=args.presets, judge=False).llm_calls
        remote_call("groq", real=False)
        body = {
            "model": _model(),
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": 1,
        }
        with httpx.Client(transport=transport, timeout=30.0) as client:
            resp = client.post(args.groq_url, headers={"Authorization": f"Bearer {key}"}, json=body)
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        print(f"error: Groq returned HTTP {exc.response.status_code}", file=sys.stderr)
        return 2
    except httpx.HTTPError as exc:
        print(f"error: Groq request failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    except Exception as exc:  # unreadable scenario or config
        print(f"error: {type(exc).__name__}", file=sys.stderr)
        return 2
    raw = resp.headers.get(HEADER)
    try:
        remaining = int(str(raw))
    except ValueError:
        print(f"error: Groq sent no usable {HEADER} header", file=sys.stderr)
        return 2
    print(f"remaining {remaining}, needed {needed}")
    return 0 if remaining >= needed else 3


if __name__ == "__main__":
    sys.exit(main())
