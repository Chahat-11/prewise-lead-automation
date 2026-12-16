"""Google Calendar event provisioning using a scoped OAuth access token."""
import hashlib
import json
import os
import time
from urllib.error import HTTPError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen


class CalendarError(RuntimeError):
    pass


def provision(lead_id, start, end):
    token = os.getenv("GOOGLE_CALENDAR_ACCESS_TOKEN")
    if not token:
        raise CalendarError("Google Calendar OAuth access token is missing")
    calendar = quote(os.getenv("GOOGLE_CALENDAR_ID", "primary"), safe="")
    event_id = hashlib.sha256(f"{lead_id}:{start}".encode()).hexdigest()
    url = f"https://www.googleapis.com/calendar/v3/calendars/{calendar}/events"

    def call(path, payload=None):
        request = Request(url + path, data=json.dumps(payload).encode() if payload else None,
                          headers={"Authorization": f"Bearer {token}",
                                   "Content-Type": "application/json"})
        with urlopen(request, timeout=5) as response:
            return json.load(response)

    payload = {
        "id": event_id, "summary": "Services consultation", "visibility": "private",
        "start": {"dateTime": start}, "end": {"dateTime": end},
        "conferenceData": {"createRequest": {"requestId": event_id,
                           "conferenceSolutionKey": {"type": "hangoutsMeet"}}},
    }
    event = {}
    for attempt in range(3):
        try:
            event = call("?conferenceDataVersion=1&sendUpdates=none", payload)
            break
        except HTTPError as error:
            if error.code == 409:
                break
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise CalendarError(f"Calendar insert failed: HTTP {error.code}") from error
        except OSError as error:
            if attempt == 2:
                raise CalendarError("Calendar insert timed out") from error
        time.sleep(.5 * (attempt + 1))
    for attempt in range(6):
        link = urlparse(event.get("hangoutLink", ""))
        if link.scheme == "https" and link.hostname == "meet.google.com":
            return {"event_id": event_id, "meet_url": link.geturl()}
        status = event.get("conferenceData", {}).get("createRequest", {}).get("status", {})
        if status.get("statusCode") == "failure":
            break
        if attempt < 5:
            time.sleep(1)
            try:
                event = call("/" + event_id)
            except OSError:
                continue
    raise CalendarError(f"Meet provisioning incomplete; reconcile Calendar event {event_id}")
