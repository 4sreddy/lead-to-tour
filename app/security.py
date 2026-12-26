import base64
import hashlib
import hmac
import os
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Header, HTTPException, Request

load_dotenv()

TALLY_SIGNING_SECRET = os.environ["TALLY_SIGNING_SECRET"]


def sign(body: bytes, secret: str) -> str:
    """Tally's signature: HMAC-SHA256 of the body, written as base64."""
    digest = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


async def verified_tally_body(
    request: Request,
    tally_signature: Annotated[str | None, Header()] = None,
) -> bytes:
    """Return the raw body, but only if Tally really sent it."""
    body = await request.body()
    expected = sign(body, TALLY_SIGNING_SECRET)
    received = tally_signature or ""

    if not hmac.compare_digest(received.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid signature")

    return body
