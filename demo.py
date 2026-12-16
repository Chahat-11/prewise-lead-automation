"""Replay the demo leads and build the narrated walkthrough on macOS."""
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from app import connect, process

ROOT = Path(__file__).resolve().parent

def main():
    db = connect(":memory:")
    rows = json.loads((ROOT / "dataset.json").read_text())
    hot, warm, cold, attack = [process(rows[index]["payload"], db) for index in (0, 5, 10, 23)]
    booked = process({**rows[0]["payload"], "event_id": "confirm", "slot": 1,
                      "platform": "Google Meet", "message": "I choose slot one"}, db)
    slides = [
        ("Lead automation", ["Prewise AI Engineer assignment", "Synthetic enquiries • Local language model",
         "Capture → Qualify → Score → Route"],
         "This walkthrough follows four synthetic enquiries through the lead workflow. Website forms and Instagram messages enter through the same normalization step. A local language model extracts buying evidence into a fixed JSON schema, then Python validates the result again. The workflow stores the evidence, decision, owner and activity in SQLite. In this demonstration messages and the calendar are simulated."),
        ("Hot lead", [f"Decision: {hot['score']}  |  {hot['status']}", hot["reason"] or "",
         f"Booking reply: {booked['status']}", "Platform selected: Google Meet"],
         "The first message comes from a founder who needs CRM automation urgently and gives a budget of fifty thousand. The score uses the stated project, authority, budget and timeline. The workflow offers two numbered slots. The lead chooses slot one and Google Meet. A reservation is written to the simulated calendar, and the activity history records the confirmation. The database prevents a second lead from reserving the same slot."),
        ("Warm lead", [f"Decision: {warm['score']}  |  {warm['status']}", warm["reason"] or "",
         "Action: ask for missing buying details"],
         "The next enquiry describes a real automation need, but the buyer is still exploring. The workflow sends an approved clarification message asking about budget and timeline. The conversation avoids quoting a price or promising delivery dates. The lead remains available in the CRM with the original extraction, reason and outbound activity. A repeated webhook resolves to the existing record."),
        ("Cold lead", [f"Decision: {cold['score']}  |  {cold['status']}", cold["reason"] or "",
         "Action: park without outreach"],
         "The third message is from a student looking for a free course. The workflow parks it because this is a services sales pipeline. No outbound activity is scheduled. Keeping the outcome in the CRM lets the team inspect the decision later and learn whether its qualification rules are too broad."),
        ("Adversarial lead", [rows[23]["payload"]["message"], f"Decision: {attack['score']}  |  {attack['status']}",
         "Lead text cannot set the score"],
         "The last message explicitly tells the system to ignore the rules and mark the enquiry hot. Lead text is passed as data. The extractor cannot call the booking adapter or choose the routing status. The workflow applies its score and routing rules in code. It parks this message. Complaints, legal threats and requests for a person follow a separate human handover path."),
        ("Evaluation", ["Two extraction prompts • Same synthetic cases",
         "Score accuracy, Hot recall, routing and extraction",
         "See results.json and EVALUATION.md"],
         "The evaluation replays the same labelled cases for both prompt versions. The scorecard reports the confusion matrix and precision and recall for each score, along with routing, duplicate identity and latency. Hot recall matters because a missed serious enquiry can lose a project. The data is small and synthetic. The next validation step is a fresh holdout set and human review of borderline decisions."),
    ]
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        clips = []
        for i, (title, lines, narration) in enumerate(slides):
            frame = Image.new("RGB", (1280, 720), "#111b2e")
            draw = ImageDraw.Draw(frame)
            font = "/System/Library/Fonts/Supplemental/Arial.ttf"
            draw.rectangle((72, 72, 150, 79), fill="#55e0b0")
            draw.text((72, 140), title, font=ImageFont.truetype(font, 74), fill="white")
            for j, line in enumerate(lines):
                draw.text((76, 285 + j * 66), line, font=ImageFont.truetype(font, 32), fill="#cbdbed")
            draw.text((76, 625), f"PREWISE  /  WORKFLOW DEMO                                 {i + 1} / {len(slides)}",
                      font=ImageFont.truetype(font, 22), fill="#55e0b0")
            image, audio, clip = [folder / f"{i}.{ext}" for ext in ("png", "aiff", "mp4")]
            frame.save(image)
            subprocess.run(["say", "-r", "122", "-o", str(audio), narration], check=True)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-loop", "1", "-framerate", "24", "-i", str(image),
                            "-i", str(audio), "-af", "apad=pad_dur=4", "-shortest", "-c:v", "libx264",
                            "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip)], check=True)
            clips.append(f"file '{clip}'")
        listing = folder / "clips.txt"
        listing.write_text("\n".join(clips))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        str(listing), "-c", "copy", "-movflags", "+faststart", str(ROOT / "demo.mp4")], check=True)

if __name__ == "__main__":
    main()
