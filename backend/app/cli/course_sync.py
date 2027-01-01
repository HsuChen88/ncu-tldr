"""Import course snapshots from ncu-course-fetcher. See ADR 0003.

Usage:
  uv run python -m app.cli.course_sync import PATH [--trigger scheduled|manual]
  uv run python -m app.cli.course_sync report-failure --stage fetch [--message TEXT] [--log-file PATH]
                                                      [--trigger scheduled|manual]

``import`` exits 0 when the courses are current (succeeded or unchanged) and 1 when the run
failed or was rejected, so the host timer sees a failure. Every outcome is recorded in
course_sync_runs; failures also mail COURSE_SYNC_ALERT_EMAILS.

``report-failure`` records a run that never reached the import — the fetcher exited
non-zero — and alerts. It exits 0 once recorded; the caller keeps its own failure status.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from app.config import get_settings
from app.core.app_logging import setup_logging
from app.db.session import async_session, engine
from app.services import course_sync_alerts
from app.services.course_sync_service import (
    SessionFactory,
    SyncOutcome,
    import_snapshot,
    mark_notified,
    record_failure,
)

# The tail is what explains a failure; a full scraper log would bury it.
_LOG_TAIL_CHARS = 1500


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m app.cli.course_sync", description="Import course snapshots.")
    commands = parser.add_subparsers(dest="command", required=True)

    importer = commands.add_parser("import", help="import one all.json snapshot")
    importer.add_argument("path", type=Path)
    importer.add_argument("--trigger", choices=("scheduled", "manual"), default="manual")

    failure = commands.add_parser("report-failure", help="record a run that failed before the import")
    failure.add_argument("--stage", choices=("fetch",), default="fetch")
    failure.add_argument("--message", default="")
    failure.add_argument("--log-file", type=Path, help="attach the tail of this log to the run")
    failure.add_argument("--trigger", choices=("scheduled", "manual"), default="manual")
    return parser.parse_args(argv)


def _read_tail(path: Path) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"(log unavailable: {exc})"
    return content[-_LOG_TAIL_CHARS:]


async def _alert(session_factory: SessionFactory, outcome: SyncOutcome) -> None:
    if outcome.failed and await course_sync_alerts.send_failure_alert(outcome):
        await mark_notified(session_factory, outcome.run_id)


async def run(argv: list[str] | None = None, session_factory: SessionFactory = async_session) -> int:
    args = _parse_args(argv)

    if args.command == "report-failure":
        message = args.message
        if args.log_file:
            message = f"{message}\n\n{_read_tail(args.log_file)}".strip()
        outcome = await record_failure(session_factory, stage=args.stage, trigger=args.trigger, message=message)
        await _alert(session_factory, outcome)
        print(f"run_id={outcome.run_id} status={outcome.status} stage={outcome.stage}")
        return 0

    try:
        raw = json.loads(args.path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        outcome = await record_failure(
            session_factory, stage="import", trigger=args.trigger, message=f"cannot read snapshot {args.path.name}: {exc}"
        )
    else:
        outcome = await import_snapshot(session_factory, raw, trigger=args.trigger)

    await _alert(session_factory, outcome)
    print(
        f"run_id={outcome.run_id} status={outcome.status} semester={outcome.semester} "
        f"affected={json.dumps(outcome.affected, sort_keys=True)}"
    )
    if outcome.error_message:
        print(outcome.error_message, file=sys.stderr)
    return 1 if outcome.failed else 0


async def _main(argv: list[str] | None) -> int:
    setup_logging(get_settings())
    try:
        return await run(argv)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    sys.exit(asyncio.run(_main(argv)))


if __name__ == "__main__":
    main()
