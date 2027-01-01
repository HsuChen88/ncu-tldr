"""Tell the operators that a course sync failed.

The host timer has no inbox of its own, so a failed or rejected run mails the addresses in
COURSE_SYNC_ALERT_EMAILS through SES. Leaving the setting empty — the local default —
sends nothing and only logs, so development never mails anyone.

Sending is best effort: a broken alert must not turn a recorded failure into a crash, and
the admin console shows the run either way.
"""

import logging
from email.utils import formataddr, parseaddr

import aioboto3
from botocore.config import Config

from app.config import Settings, get_settings
from app.core.logging_utils import mask_email
from app.services.course_sync_service import SyncOutcome

logger = logging.getLogger(__name__)

# The sync already finished; an alert that hangs only delays the timer's exit.
_SES_CONFIG = Config(connect_timeout=5, read_timeout=10, retries={"max_attempts": 2, "mode": "standard"})


def alert_recipients(settings: Settings) -> list[str]:
    return [address.strip() for address in settings.course_sync_alert_emails.split(",") if address.strip()]


def _render(outcome: SyncOutcome, settings: Settings) -> tuple[str, str]:
    stage = "抓取" if outcome.stage == "fetch" else "匯入"
    label = "被擋下" if outcome.status == "rejected" else "失敗"
    subject = f"[NCU-TLDR] 課程同步{stage}{label}（run #{outcome.run_id}）"
    body = "\n".join(
        [
            f"課程同步 run #{outcome.run_id} {stage}{label}。",
            "",
            f"狀態：{outcome.status}",
            f"階段：{outcome.stage}",
            f"學期：{outcome.semester or '—'}",
            "",
            "錯誤訊息：",
            outcome.error_message or "（無）",
            "",
            f"管理後台：{settings.verify_base_url}/admin?tab=course-sync",
        ]
    )
    return subject, body


async def send_failure_alert(outcome: SyncOutcome, settings: Settings | None = None) -> bool:
    """Mail the failure; return whether it was sent."""
    settings = settings or get_settings()
    recipients = alert_recipients(settings)
    if not recipients:
        logger.warning("Course sync alert not sent: COURSE_SYNC_ALERT_EMAILS is empty run_id=%s", outcome.run_id)
        return False

    subject, body = _render(outcome, settings)
    name, address = parseaddr(settings.email_from)
    session = aioboto3.Session(
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.aws_region,
    )
    try:
        async with session.client("ses", config=_SES_CONFIG) as client:
            await client.send_email(
                Source=formataddr((name, address)),
                Destination={"ToAddresses": recipients},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
                },
            )
    except Exception:
        logger.exception("Course sync alert failed to send run_id=%s", outcome.run_id)
        return False

    logger.info(
        "Course sync alert sent run_id=%s to=%s",
        outcome.run_id,
        ",".join(mask_email(r) for r in recipients),
    )
    return True
