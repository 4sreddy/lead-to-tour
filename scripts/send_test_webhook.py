"""Pretend to be Tally: sign a sample tour request and send it to the local server."""

import argparse
import json
import uuid
from pathlib import Path

import httpx

from app.security import TALLY_SIGNING_SECRET, sign

parser = argparse.ArgumentParser()
parser.add_argument("--event-id", default=str(uuid.uuid4()))
parser.add_argument("--bad-signature", action="store_true")
parser.add_argument("--url", default="http://localhost:8010/webhooks/tally")
args = parser.parse_args()

event = json.loads((Path(__file__).parent / "sample_event.json").read_text())
event["eventId"] = args.event_id
body = json.dumps(event).encode()
signature = "wrong" if args.bad_signature else sign(body, TALLY_SIGNING_SECRET)

response = httpx.post(
    args.url,
    content=body,
    headers={"Content-Type": "application/json", "Tally-Signature": signature},
)
print(response.status_code, response.json())
