"""Send existing pending reviews that have no moderation job to AI moderation.

Usage: uv run python -m app.cli.backfill_review_moderation [--dry-run] [--limit N]
       [--batch-size 50] [--spread-seconds S]

Requires the AI worker to be running to process the enqueued jobs. Prints counts only.
"""

import argparse
import asyncio

from arq import create_pool
from arq.connections import RedisSettings

from app.config import get_settings
from app.db.session import async_session, engine
from app.services.review_moderation_service import backfill_moderation_jobs


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send existing pending reviews to AI moderation.")
    parser.add_argument("--dry-run", action="store_true", help="only count candidates; create nothing")
    parser.add_argument("--limit", type=int, default=None, help="maximum number of reviews to process")
    parser.add_argument("--batch-size", type=int, default=50, help="reviews per transaction (default 50)")
    parser.add_argument("--spread-seconds", type=int, default=0, help="stagger enqueue delays evenly over this many seconds")
    return parser.parse_args(argv)


async def _run(args: argparse.Namespace) -> dict[str, int]:
    arq = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
    try:
        return await backfill_moderation_jobs(
            async_session,
            arq,
            limit=args.limit,
            batch_size=args.batch_size,
            spread_seconds=args.spread_seconds,
            dry_run=args.dry_run,
        )
    finally:
        await arq.aclose()
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    counts = asyncio.run(_run(_parse_args(argv)))
    print(" ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
