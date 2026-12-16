"""Consultation slot offers and reservations."""
import os
from calendar_api import provision
from datetime import datetime, timedelta, timezone

def offer_slots():
    first = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=10, minute=0, second=0, microsecond=0)
    return [(first + timedelta(hours=index)).isoformat() for index in range(2)]

def reserve(db, lead, choice, platform):
    offer = next(item for item in reversed(lead["history"]) if item.get("action") == "booking_question")
    if type(choice) is not int or not 1 <= choice <= len(offer["slots"]):
        raise ValueError("Choose an offered slot by number")
    if platform not in ("Google Meet", "Teams"):
        raise ValueError("Choose Google Meet or Teams")
    slot = offer["slots"][choice - 1]
    if datetime.fromisoformat(slot) <= datetime.now(timezone.utc):
        raise ValueError("The offer has expired")
    db.execute("INSERT INTO bookings VALUES (?,?,?)", (lead["id"], slot, platform))
    if os.getenv("LEAD_CALENDAR_BACKEND") == "google":
        if platform != "Google Meet":
            raise ValueError("The live calendar supports Google Meet")
        end = (datetime.fromisoformat(slot) + timedelta(minutes=30)).isoformat()
        conference = provision(lead["id"], slot, end)
        return {"action": "booking_confirmed", "slot": slot, "platform": platform,
                "simulated": False, **conference,
                "text": f"Your consultation is booked. Join at {conference['meet_url']}."}
    return {"action": "booking_confirmed", "slot": slot, "platform": platform,
            "simulated": True, "text": "Your consultation has been reserved in the demo calendar."}
