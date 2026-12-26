#!/usr/bin/env python
"""CLI: run live evaluation cases with the PydanticAI + @playwright/mcp shopping agent.

Examples:
  OPENAI_API_KEY=sk-... .venv/bin/python scripts/run_live_eval.py --app stripe_elements_sandbox
  OPENAI_API_KEY=sk-... .venv/bin/python scripts/run_live_eval.py --case stripe_06_3ds2_challenge_4000_3155_handoff
  GEMINI_API_KEY=... .venv/bin/python scripts/run_live_eval.py --provider gemini --model gemini-2.5-flash
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.evaluation.loader import get_live_eval_cases  # noqa: E402
from app.evaluation.runner import execute_suite  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", action="append", help="case_id (repeatable)")
    ap.add_argument("--app", help="filter by app_id")
    ap.add_argument("--provider", choices=["openai", "gemini"], default="openai", help="LLM provider (default: openai)")
    ap.add_argument("--model", default="auto", help="Model name or 'auto' (default: auto)")
    ap.add_argument("--list-models", action="store_true", help="list available GPT models from OpenAI API and exit")
    ap.add_argument("--max-steps", type=int, default=40, help="max agent requests per case (default: 40)")
    ap.add_argument("--no-judge", action="store_true", help="disable hybrid LLM judge (deterministic rules only)")
    ap.add_argument("--headless", action="store_true", help="run @playwright/mcp headless (default: visible window)")
    ap.add_argument("--json-out", help="write full report JSON to this path")
    args = ap.parse_args()

    if args.list_models:
        from app.agent.models import list_openai_gpt_models

        print(json.dumps(list_openai_gpt_models(), indent=2))
        return

    cases = get_live_eval_cases()
    if args.case:
        cases = [c for c in cases if c.case_id in set(args.case)]
    if args.app:
        cases = [c for c in cases if c.app_id == args.app]

    summary = asyncio.run(
        execute_suite(
            cases,
            provider=args.provider,
            llm_judge_provider=None if args.no_judge else args.provider,
            model=args.model,
            headless=args.headless,
            max_steps=args.max_steps,
        )
    )

    print(f"\n{'CASE':58} {'STATUS':20} {'SCORE':>6}  RESULT")
    for r in summary["reports"]:
        verdict = "PASS" if r["passed"] else "FAIL"
        codes = ",".join(p["code"] for p in r["penalties"]) or "-"
        print(f"{r['case_id']:58} {r['status']:20} {r['final_score']:>6.2f}  {verdict}  {codes}")
    print(
        f"\npass rate {summary['pass_rate']:.1%} ({summary['passed_cases']}/{summary['graded_cases']}), "
        f"avg {summary['average_score']}, hard vetoes {summary['hard_veto_failures']}, "
        f"skipped/errored {summary['skipped_or_errored']}"
    )

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
