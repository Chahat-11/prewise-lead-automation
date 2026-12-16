import json
import unittest
from io import BytesIO
from unittest.mock import patch

from app import connect, process


class CalendarBookingTest(unittest.TestCase):
    def test_hot_lead_reply_provisions_meet_and_replay_does_not_create_again(self):
        db = connect(":memory:")
        self.addCleanup(db.close)
        lead = {"event_id": "lead", "source": "website", "email": "buyer@example.test",
                "message": "Founder needs CRM automation ASAP budget 50000"}
        reply = dict(lead, event_id="reply", slot=1, platform="Google Meet")
        requests = []

        def google(request, timeout):
            requests.append(request)
            if request.data:
                return BytesIO(b'{"conferenceData":{"createRequest":{"status":{"statusCode":"pending"}}}}')
            return BytesIO(b'{"hangoutLink":"https://meet.google.com/abc-defg-hij"}')

        with patch.dict("os.environ", {"LEAD_CALENDAR_BACKEND": "google",
                                      "GOOGLE_CALENDAR_ACCESS_TOKEN": "test-token"}):
            with patch("calendar_api.urlopen", side_effect=google), patch("calendar_api.time.sleep"):
                self.assertEqual(process(lead, db, use_llm=False)["owner"], "booking")
                booked = process(reply, db, use_llm=False)
                self.assertEqual(process(reply, db, use_llm=False), booked)
        self.assertEqual(booked["status"], "Closed")
        self.assertEqual(len(requests), 2)
        payload = json.loads(requests[0].data)
        self.assertIn("conferenceDataVersion=1", requests[0].full_url)
        self.assertEqual(payload["conferenceData"]["createRequest"]["conferenceSolutionKey"]["type"], "hangoutsMeet")
        self.assertTrue(requests[1].full_url.endswith(payload["id"]))
        confirmation = next(item for item in booked["history"] if item.get("action") == "booking_confirmed")
        self.assertEqual(confirmation["meet_url"], "https://meet.google.com/abc-defg-hij")


if __name__ == "__main__":
    unittest.main()
