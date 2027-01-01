"""Grant points for existing reviews according to their current moderation status.

Usage: uv run python -m app.cli.backfill_review_points [--dry-run]

Reconciles every review oldest first; safe to rerun. Prints counts only.
"""

import argparse
import asyncio

from app.db.session import async_session, engine
from app.services.review_points_service import backfill_review_points


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Grant review points for existing reviews.")
    parser.add_argument("--dry-run", action="store_true", help="report what would change; write nothing")
    return parser.parse_args(argv)


async def _run(args: argparse.Namespace) -> dict[str, int]:
    try:
        return await backfill_review_points(async_session, dry_run=args.dry_run)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    counts = asyncio.run(_run(_parse_args(argv)))
    print(" ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
