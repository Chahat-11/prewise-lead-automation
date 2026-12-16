# Lead automation prototype

Run `python3 evaluate.py` from this directory. Python 3.10+ and standard library only. The script writes `results.json`. All contacts are synthetic. The two channels are simulated payloads. Messages are logged as activity and no external delivery occurs.

## Architecture

```mermaid
flowchart LR
Instagram --> Normalize
Website --> Normalize
Normalize --> Deduplicate
Deduplicate --> Qualify
Qualify --> Score
Score --> CRM[(SQLite)]
Score -->|Hot| Booking[Consultation invitation]
Score -->|Warm| Followup[Clarifying follow-up]
Score -->|Cold| Park
Qualify -->|Sensitive or no contact| Human
CRM --> Audit
Qualify -->|Failure| Errors[Error queue]
```

Qualification uses Qwen 2.5 3B through local Ollama by default. Install Ollama, run `ollama pull qwen2.5:3b`, and start `ollama serve`. The optional OpenAI backend uses `LEAD_BACKEND=openai` and `OPENAI_API_KEY`. See [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat).

Run `python3 replay.py < payload.json` for individual requests. Example payload:

```json
{"event_id":"lead-1","source":"website","email":"founder@example.test","message":"Founder needs CRM automation ASAP. Budget 50000."}
```

Reply with a distinct event ID and the same email. Include `"slot":1` and `"platform":"Google Meet"` to select the first slot. Teams is also supported. Two numbered UTC slots are offered for tomorrow. The simulation reserves a slot transactionally and stores the selected meeting platform. It does not create a provider event or a join URL. A conflicting or expired selection goes to human review. The booking confirmation is the second and final automated message.

Identity is email, phone, or handle in that order. This resolves cross-channel duplicates when the same email is provided. Repeated event IDs are idempotent. Missing identity falls back to a message hash. SQLite transactions protect the lead and event write. Processing exceptions enter `errors`. Audit entries mask email local parts and phone digits. The initial outreach is capped at one message. Booking permits one confirmation. Opt-out and sensitive phrases bypass scoring. Environment variables would hold any future external credentials.

## Scoring rubric

Need, decision authority, budget, and urgent timeline each add 2 points. Hot is at least 6, Warm is 2–4, and Cold is 0. Students, job seekers, spam, and explicit browsing are Cold. This favors services enquiries with a real project, buying authority, and a near-term decision. Unclear enquiries receive a conservative score. Missing contact goes to human review. A consultation invitation asks for a suitable time without inventing availability.

## Prompt pack and schema

The versioned prompt pack and JSON schema live in `llm.py`. V1 asks for explicit evidence with short instructions. V2 defines urgency and decision authority and asks the model to tolerate typos and Hinglish. Both use the same scoring thresholds. The model only extracts evidence. Python validates each result, retries invalid output with repair instructions, and queues failures for review. No model output can directly trigger a tool.

## Product brief

A small services sales team needs to capture enquiries quickly, identify likely buyers, and hand off sensitive or uncertain cases. Automation covers intake, extraction, scoring, and one simulated response. A human handles complaints, legal threats, requests for a person, and missing contact. Proposed success measures are median time to first response, Hot recall, and handover acceptance. Risks include incomplete identity, phrase-based sensitivity detection, and incorrect qualification. Human review of outcomes should inform future rubric updates.

## Evaluation and reflection

See [evaluation report](EVALUATION.md), [dataset](dataset.json), and [results](results.json). The data was authored during development and is useful for regression checks. An independently labelled holdout would give a stronger estimate of accuracy.

The demo video covers Hot booking, Warm clarification, Cold parking and an adversarial message. Regenerate it on macOS with `python3 -m pip install Pillow`, FFmpeg, and `python3 demo.py`.

AI coding assistance was used to write the workflow, synthetic dataset, evaluation, documentation, and demo generator.

See the [product brief](PRD.md) for users, pilot metrics and the human handover. The [narrated demo](demo.mp4) runs for about three minutes.

## Live Google Calendar booking

Enable Google Calendar API in your OAuth project. Obtain an OAuth access token for the calendar owner with the `https://www.googleapis.com/auth/calendar.events` scope. Supply the short-lived token at runtime as `GOOGLE_CALENDAR_ACCESS_TOKEN`, set `LEAD_CALENDAR_BACKEND=google`, and optionally set `GOOGLE_CALENDAR_ID` (defaults to `primary`). Use the same configuration for intake and reply. Refresh the token outside the app when it expires.

A Google Meet slot selection creates a private 30-minute calendar event. Google provisions the conference, and the booking stores its event ID and adds the returned Meet link to the confirmation. The CRM confirmation is logged for delivery by the channel adapter. The calendar request includes no guests. The same booking uses the same Calendar event ID on retry. If conference creation remains incomplete, the booking goes to human review with the event reference when available. Reconcile that event before rebooking.

Run `python3 -m unittest test_calendar` for the full app replay with an HTTP test double, including asynchronous conference creation and duplicate replay. A separate live Calendar connector smoke test confirmed Google created a real event and Meet link. The standalone app's OAuth call requires a separately provisioned access token and was tested with the HTTP double.

[Google Calendar event creation and Meet conferencing](https://developers.google.com/workspace/calendar/api/guides/create-events)
