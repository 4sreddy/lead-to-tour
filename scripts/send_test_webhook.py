"""Pretend to be Tally: sign a sample tour request and send it to the local server."""

import argparse
import json
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx

from app.security import TALLY_SIGNING_SECRET, sign

parser = argparse.ArgumentParser()
parser.add_argument("--event-id", default=None)
parser.add_argument("--bad-signature", action="store_true")
parser.add_argument("--url", default="http://localhost:8010/webhooks/tally")
args = parser.parse_args()

event = json.loads((Path(__file__).parent / "sample_event.json").read_text())
event["eventId"] = args.event_id or str(uuid.uuid4())

# Keep the sample's dates in the future, whenever this runs.
dates = {
    "Tour Date": date.today() + timedelta(days=7),
    "Move-in Date": date.today() + timedelta(days=45),
}
for field in event["data"]["fields"]:
    if field["label"] in dates:
        field["value"] = dates[field["label"]].isoformat()

body = json.dumps(event).encode()
signature = "wrong" if args.bad_signature else sign(body, TALLY_SIGNING_SECRET)

response = httpx.post(
    args.url,
    content=body,
    headers={"Content-Type": "application/json", "Tally-Signature": signature},
)
print(response.status_code, response.json())
