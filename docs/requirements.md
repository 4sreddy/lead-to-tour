# Requirements

## Problem

Tour requests arrive through a web form. Someone then has to copy each one into the CRM, book the tour and tell a leasing agent. That takes time, and leads can be missed or entered twice.

## Goal

Every valid tour request becomes one CRM contact, one calendar booking and one agent alert, with no retyping.

## Users

| User | Need |
|---|---|
| Prospect | Request a tour once and get a booking |
| Leasing agent | Hear about new tours quickly, with useful context |
| Operations | See what failed, and fix it without asking the prospect to resubmit |

## Must do

1. Accept requests only from the real form.
2. Handle the same event twice without creating a second record.
3. Check required fields and flag bad data.
4. Add rent context for the community's metro.
5. Create or update the contact in the CRM.
6. Book the tour, or flag it if the time is not available.
7. Alert the leasing agent.
8. Retry temporary failures, and allow failed events to be replayed.

## Systems

Tally (form), Rent Comps API (rent data), HubSpot (CRM), Cal.com (calendar), Slack (alerts).

## Assumptions

- Each form choice matches one known community.
- An email address identifies a person.
- Tour times are in the community's local time zone.

## Out of scope

- Lease applications, screening and payments.
- Scoring or ranking prospects. Rent context describes the market, not the person.
- Property management systems such as Yardi, RealPage or Entrata.
- Real prospect data. Testing uses made-up leads.
