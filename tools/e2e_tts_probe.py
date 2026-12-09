"""Probe edge-tts live, with no cache: the e2e agent speaks through it even on a cache hit.

Usage: python -m tools.e2e_tts_probe
Synthesizes the synthetic text "ping". Exit 0 on non-empty audio within 30 s, else 2.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from parakh.tts.engine import EdgeTTSEngine, TTSEngine

TIMEOUT_S = 30.0


def main(argv: list[str] | None = None, engine: TTSEngine | None = None) -> int:
    argparse.ArgumentParser(prog="e2e_tts_probe", description=__doc__).parse_args(argv)
    engine = engine or EdgeTTSEngine()
    try:
        audio = asyncio.run(
            asyncio.wait_for(
                engine.synthesize("ping", "en-IN-NeerjaNeural", "+0%", "+0Hz"), TIMEOUT_S
            )
        )
    except Exception as exc:
        print(f"edge-tts probe failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    if not audio:
        print("edge-tts probe failed: no audio", file=sys.stderr)
        return 2
    print(f"edge-tts probe ok: {len(audio)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
