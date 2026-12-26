"""Threshold calibration for the Jev review moderation rules.

collect:  JEV_PROVIDER=typesafe uv run python scripts/jev_calibrate.py collect --samples IN.jsonl --out OUT.jsonl
evaluate: uv run python scripts/jev_calibrate.py evaluate --collected OUT.jsonl --labels LABELS.json [--thresholds 0.6,0.7]

Samples and outputs contain review text / provider answers: never commit them.
The API key is read through Settings and is never printed or written.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.services.jev.calibration import (  # noqa: E402
    DEFAULT_THRESHOLDS,
    LABELS,
    best_safe_thresholds,
    build_input,
    evaluate,
    make_record,
    parse_thresholds,
)
from app.services.jev.errors import JevTransientError  # noqa: E402
from app.services.jev.typesafe import TypeSafeJevReviewer  # noqa: E402


async def collect(samples_path: str, out_path: str) -> int:
    settings = get_settings()
    if settings.jev_provider != "typesafe" or not settings.typesafe_api_key:
        print("collect requires JEV_PROVIDER=typesafe and a configured TYPESAFE_API_KEY", file=sys.stderr)
        return 2
    reviewer = TypeSafeJevReviewer(
        settings.typesafe_api_key,
        model=settings.jev_model,
        base_url=settings.typesafe_base_url,
        timeout_seconds=settings.jev_request_timeout_seconds,
        input_cost_per_million_usd=settings.jev_input_cost_per_million_usd,
    )
    lines = [ln for ln in Path(samples_path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    failures = 0
    try:
        with Path(out_path).open("w", encoding="utf-8") as out:
            for index, line in enumerate(lines):
                sample = json.loads(line)
                inp = build_input(sample, index)
                try:
                    try:
                        result, answers = await reviewer.review_raw(inp)
                    except JevTransientError:
                        result, answers = await reviewer.review_raw(inp)
                except Exception as exc:  # noqa: BLE001 - report code only, never bodies
                    failures += 1
                    print(f"{sample['id']}: failed ({getattr(exc, 'code', type(exc).__name__)})", file=sys.stderr)
                    continue
                out.write(json.dumps(make_record(sample["id"], result, answers), ensure_ascii=False) + "\n")
                out.flush()
                print(f"{sample['id']}: ok")
    finally:
        await reviewer.aclose()
    print(f"collected {len(lines) - failures}/{len(lines)} -> {out_path}")
    return 1 if failures else 0


def run_evaluate(collected: str, labels_path: str, thresholds: list[float]) -> int:
    records = [json.loads(ln) for ln in Path(collected).read_text(encoding="utf-8").splitlines() if ln.strip()]
    labels = json.loads(Path(labels_path).read_text(encoding="utf-8"))
    reports = evaluate(records, labels, thresholds)
    for r in reports:
        print(f"\n=== threshold {r.threshold:.2f}  (n={len(r.outcomes)})")
        print("confusion (label -> predicted):")
        for label in LABELS:
            row = {p: r.confusion.get((label, p), 0) for p in LABELS}
            print(f"  {label:13s} " + "  ".join(f"{p}={c}" for p, c in row.items()))
        print(f"false collapses: {len(r.false_collapse_ids)} {r.false_collapse_ids}")
        print(f"missed collapses: {len(r.missed_collapse_ids)} {r.missed_collapse_ids}")
        print(f"auto-decided rate: {r.auto_decided_rate:.2%}")
    print("\nper-id outcomes (label | " + " ".join(f"{r.threshold:.2f}" for r in reports) + ")")
    for sid in sorted(labels):
        if sid in reports[0].outcomes:
            print(f"  {sid:8s} {labels[sid]:13s} | " + " ".join(r.outcomes[sid][:4] for r in reports))
    best = best_safe_thresholds(reports)
    if best:
        rate = next(r.auto_decided_rate for r in reports if r.threshold == best[0])
        print(f"\nzero false collapses, best auto-decided rate {rate:.2%} at thresholds: {best}")
    else:
        print("\nno threshold achieves zero false collapses")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--samples", required=True)
    c.add_argument("--out", required=True)
    e = sub.add_parser("evaluate")
    e.add_argument("--collected", required=True)
    e.add_argument("--labels", required=True)
    e.add_argument("--thresholds", default=",".join(str(t) for t in DEFAULT_THRESHOLDS))
    args = parser.parse_args()
    if args.cmd == "collect":
        return asyncio.run(collect(args.samples, args.out))
    return run_evaluate(args.collected, args.labels, parse_thresholds(args.thresholds))


if __name__ == "__main__":
    raise SystemExit(main())
