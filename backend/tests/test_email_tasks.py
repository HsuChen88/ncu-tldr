from email import message_from_string
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from botocore.exceptions import ClientError

from app.tasks.email_tasks import _CC_ADDRESS, send_verification_email_task

_TO_ADDRESS = "109999001@cc.ncu.edu.tw"


def _patched_ses_client(client: AsyncMock):
    """Patch the aioboto3 session so ``async with session.client("ses")`` yields ``client``."""
    session = MagicMock()
    session.client.return_value.__aenter__ = AsyncMock(return_value=client)
    session.client.return_value.__aexit__ = AsyncMock(return_value=False)
    return patch("app.tasks.email_tasks.aioboto3.Session", return_value=session)


async def test_send_verification_email_task_success() -> None:
    ses = AsyncMock()
    ses.send_raw_email.return_value = {"MessageId": "test-123"}

    with _patched_ses_client(ses):
        result = await send_verification_email_task({}, _TO_ADDRESS, "test-token-abc")

    assert result is True
    call_kwargs = ses.send_raw_email.await_args.kwargs
    assert call_kwargs["Destinations"] == [_TO_ADDRESS, _CC_ADDRESS]

    msg = message_from_string(call_kwargs["RawMessage"]["Data"])
    html_body = msg.get_payload()[0].get_payload(decode=True).decode("utf-8")
    assert "test-token-abc" in html_body


async def test_send_verification_email_task_ses_error_reraises() -> None:
    ses = AsyncMock()
    ses.send_raw_email.side_effect = ClientError(
        {"Error": {"Code": "MessageRejected", "Message": "rejected"}},
        "SendRawEmail",
    )

    with _patched_ses_client(ses), pytest.raises(ClientError):
        await send_verification_email_task({}, _TO_ADDRESS, "test-token-abc")
