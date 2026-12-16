# Lead qualification and consultation booking

## Users and problem

A technology services business receives sales enquiries through Instagram and its site. Sales coordinators currently read every message, reconcile duplicate contacts, and decide who should receive a response. Prospective buyers wait, and an urgent enquiry may be missed when the team is busy.

## Workflow

Intake records each inbound event and attaches it to a CRM lead by contact identifier. The qualifier extracts the stated technology need, budget, timing, buying authority, company and location. The workflow applies a published score and records the evidence. Hot leads receive a choice of consultation times. Warm leads receive one question about budget and timing. Cold leads are parked.

The sales coordinator handles complaints, legal threats, requests for a person, missing contact, repeated extraction failure and booking conflicts. The CRM history gives the coordinator the source, masked input, evidence and action taken. The coordinator decides whether to respond or close. Opt-out blocks further automated outreach.

## Success measures

- Median time from intake to first response under one minute in the pilot.
- Hot recall of at least 90% on independently labelled enquiries.
- At least 80% of handovers accepted or reassigned within one business day.
- Zero duplicate messages from identical webhook replay.

## Pilot assumptions and risks

Use synthetic payloads, simulated message delivery and a local calendar in the evaluation. Match cross-channel leads by a shared identifier. Monitor missed matches and review ambiguous cases before adding fuzzy identity matching. Track Hot precision alongside recall so the team can see how often the system offers an unnecessary consultation. Confirm provider availability and consent before enabling real calendar delivery.
