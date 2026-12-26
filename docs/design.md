# Design

## Flow

```mermaid
flowchart LR
    A[Tally form] -->|signed webhook| B[Receiver]
    B --> C[(Postgres)]
    C --> D[Worker]
    D --> E[Validate]
    E --> F[Rent Comps API]
    F --> G[HubSpot]
    G --> H[Cal.com]
    H --> I[Slack]
```

The receiver checks the signature, saves the event and answers right away. A worker then does the slow steps in order. If HubSpot is down, the lead is already safe in Postgres.

## Event status

| Status | Meaning |
|---|---|
| `received` | Saved, waiting for the worker |
| `processing` | The worker is on it |
| `retrying` | A step failed for now. It runs again at a set time |
| `completed` | Every step finished |
| `needs_review` | A person must fix something, such as an unknown community |
| `failed` | Retries ran out. It can be replayed |

## Avoiding duplicates

1. **Same event twice:** the database allows each Tally event ID once.
2. **Same person twice:** HubSpot contacts are matched by email, so a second request updates the contact.
3. **Retry after a partial failure:** each finished step saves its result, such as the HubSpot contact ID. A retry continues from the first unfinished step.

## Errors

| Problem | Examples | Action |
|---|---|---|
| Temporary | Timeout, 429, 500 to 599 | Retry with growing waits |
| Expired login | 401 from HubSpot | Refresh the token, then try once more |
| Bad data | Missing email, unknown community | `needs_review`, no retry |
| Time not available | Cal.com slot is taken | Keep the contact, alert the agent |
| Rent Comps API still down after 3 tries | Server outage | Continue without rent data. It should never block a tour |

### Retry schedule

| After attempt | Wait |
|---|---|
| 1 | 30 seconds |
| 2 | 2 minutes |
| 3 | 10 minutes |
| 4 | 1 hour |
| 5 | Stop and mark `failed` |

### If the worker crashes

The worker claims an event for five minutes. If it stops halfway, the claim runs out and the event is picked up again.

## Field mapping

| Form field | Tally type | Lead field | HubSpot property | Cal.com | Rule |
|---|---|---|---|---|---|
| First name | `INPUT_TEXT` | `first_name` | `firstname` | Attendee name | Trim spaces. Required |
| Last name | `INPUT_TEXT` | `last_name` | `lastname` | Attendee name | Trim spaces. Required |
| Email | `INPUT_EMAIL` | `email` | `email` (match key) | Attendee email | Lowercase. Required |
| Phone Number | `INPUT_PHONE_NUMBER` | `phone` | `phone` | Not sent | Keep as `+12145550123` |
| Community | `DROPDOWN` | `community_code` | `tour_community` (custom) | Event type | Option ID → text → community code |
| Bedrooms | `INPUT_NUMBER` | `bedrooms` | `bedrooms_wanted` (custom) | Not sent | Whole number, 0 or more |
| Maximum monthly rent | `INPUT_NUMBER` | `max_rent` | `max_rent` (custom) | Not sent | Greater than 0 |
| Move-in date | `INPUT_DATE` | `move_in_date` | `move_in_date` (custom) | Not sent | Not before the day the form was sent |
| Tour date and time | `INPUT_DATE`, `DROPDOWN` | `tour_start` | Not sent | Start time | Combine in the community's time zone, then convert to UTC. Must be after the form was sent |

Capital letters and extra spaces in form labels are ignored.

### Added by the system

| Lead field | Source | Goes to |
|---|---|---|
| `cbsa_code` | Community list | Rent Comps API request |
| `metro_rent` | Rent Comps API | Slack alert |
| `metro_rent_yoy_pct` | Rent Comps API | Slack alert |
| `metro_forecast_label` | Rent Comps API | Slack alert |
| `metro_data_month` | Rent Comps API | Slack alert |
| `hubspot_contact_id` | HubSpot | Slack alert link |
| `booking_id` | Cal.com | Slack alert |

### Communities

These are made up. Each one links a form choice to a metro and a time zone.

| Form text | Code | CBSA | Time zone |
|---|---|---|---|
| Trinity Uptown (Dallas) | `TRINITY` | 19100 | America/Chicago |
| Cedar Row (Austin) | `CEDAR` | 12420 | America/Chicago |
