"""Demo data: the 6 core scenarios, a second (Sunday) movie ticket, and 10 unrelated items.

Images and the flight PDF are drawn with Pillow so the app has real originals to show
(the movie tickets carry scannable QR codes). By default items are inserted already
extracted, so seeding costs no AI quota; process_with_ai=True runs them through the
real pipeline instead.
"""

import io
from datetime import datetime, timedelta

import qrcode
from PIL import Image, ImageDraw, ImageFont

from app.config import get_settings
from app.services.items import new_item, normalize_fields, utcnow
from app.services.worker import enqueue, link_supersedes, make_thumbnail, write_chunks
from app.storage import get_storage


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _png(im: Image.Image) -> bytes:
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def _qr(data: str, size: int) -> Image.Image:
    return qrcode.make(data).get_image().convert("RGB").resize((size, size))


def ticket_image(brand: str, color: str, movie: str, theatre: str, when: datetime, seats: str, booking: str) -> bytes:
    im = Image.new("RGB", (900, 420), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 900, 70], fill=color)
    d.text((24, 16), brand, fill="white", font=_font(34))
    d.text((24, 95), movie, fill="black", font=_font(36))
    d.text((24, 150), theatre, fill="#333", font=_font(24))
    d.text((24, 200), when.strftime("%A, %d %b %Y"), fill="#333", font=_font(24))
    d.text((24, 240), when.strftime("Show: %I:%M %p"), fill="#333", font=_font(24))
    d.text((24, 290), f"Seats: {seats}   Screen 3", fill="black", font=_font(26))
    d.text((24, 350), f"Booking ID: {booking}", fill="black", font=_font(24))
    im.paste(_qr(f"{brand}|{booking}|{seats}", 260), (610, 110))
    return _png(im)


def pan_image(name: str, father: str, dob: str, pan: str) -> bytes:
    im = Image.new("RGB", (860, 540), "#e8f1f8")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 860, 80], fill="#1f4e79")
    d.text((24, 14), "INCOME TAX DEPARTMENT        GOVT. OF INDIA", fill="white", font=_font(26))
    d.text((24, 48), "Permanent Account Number Card", fill="white", font=_font(20))
    d.rectangle([640, 120, 820, 330], outline="#1f4e79", width=3)
    d.text((680, 215), "PHOTO", fill="#1f4e79", font=_font(24))
    d.text((24, 120), "Name", fill="#555", font=_font(18))
    d.text((24, 145), name, fill="black", font=_font(30))
    d.text((24, 200), "Father's Name", fill="#555", font=_font(18))
    d.text((24, 225), father, fill="black", font=_font(30))
    d.text((24, 280), "Date of Birth", fill="#555", font=_font(18))
    d.text((24, 305), dob, fill="black", font=_font(30))
    d.text((24, 380), "Permanent Account Number", fill="#555", font=_font(18))
    d.text((24, 410), pan, fill="black", font=_font(44))
    return _png(im)


def whiteboard_image(lines: list[str]) -> bytes:
    im = Image.new("RGB", (1000, 640), "#f7f7f2")
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 990, 630], outline="#999", width=8)
    y = 50
    for i, line in enumerate(lines):
        d.text((50, y), line, fill="#1a3d8f" if i == 0 else ("#b22" if "metric" in line.lower() else "#222"),
               font=_font(42 if i == 0 else 32))
        y += 80 if i == 0 else 62
    return _png(im)


def boarding_pass_image(name: str, flight: str, frm: str, to: str, when: datetime, seat: str, gate: str,
                        boarding: datetime, pnr: str) -> bytes:
    im = Image.new("RGB", (1000, 400), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1000, 70], fill="#001b94")
    d.text((24, 16), "IndiGo   BOARDING PASS", fill="white", font=_font(32))
    d.text((24, 95), name, fill="black", font=_font(28))
    d.text((24, 140), f"{frm}  →  {to}", fill="black", font=_font(44))
    d.text((24, 210), f"Flight {flight}   {when:%d %b %Y}   Departs {when:%H:%M}", fill="#222", font=_font(24))
    d.text((24, 255), f"Seat {seat}   Gate {gate}   Boarding {boarding:%H:%M}", fill="black", font=_font(30))
    d.text((24, 320), f"PNR {pnr}   Seq 087   Zone 2", fill="#222", font=_font(24))
    im.paste(_qr(f"M1{name}/{pnr}/{flight}/{seat}", 240), (730, 110))
    return _png(im)


def flight_ticket_pdf(name: str, flight: str, frm: str, to: str, when: datetime, pnr: str) -> bytes:
    im = Image.new("RGB", (1240, 1754), "white")
    d = ImageDraw.Draw(im)
    d.text((80, 80), "IndiGo  e-Ticket / Itinerary", fill="#001b94", font=_font(52))
    rows = [
        ("Passenger", name), ("PNR / Booking Ref", pnr), ("Flight", flight),
        ("From", frm), ("To", to), ("Date", when.strftime("%A, %d %B %Y")),
        ("Departure", when.strftime("%H:%M")), ("Arrival", (when + timedelta(hours=2, minutes=45)).strftime("%H:%M")),
        ("Fare", "INR 6,482 (paid)"), ("Baggage", "15 kg check-in, 7 kg cabin"),
    ]
    y = 220
    for k, v in rows:
        d.text((80, y), k, fill="#555", font=_font(30))
        d.text((520, y), v, fill="black", font=_font(34))
        y += 80
    d.text((80, y + 40), "Web check-in opens 48 hours before departure.", fill="#555", font=_font(28))
    out = io.BytesIO()
    im.save(out, "PDF", resolution=150)
    return out.getvalue()


def bill_image() -> bytes:
    im = Image.new("RGB", (800, 900), "white")
    d = ImageDraw.Draw(im)
    d.text((40, 40), "BESCOM - Electricity Bill", fill="#0a5", font=_font(40))
    for i, line in enumerate(["Account: 7012-5543-21", "Billing period: Oct 2026", "Units consumed: 286",
                              "Amount due: Rs 1,842", "Due date: see below", "Pay via UPI / BESCOM app"]):
        d.text((40, 140 + i * 70), line, fill="black", font=_font(30))
    return _png(im)


def _at(day: datetime, hh: int, mm: int) -> datetime:
    return day.replace(hour=hh, minute=mm, second=0, microsecond=0)


def demo_items(now: datetime) -> list[dict]:
    """Each entry: raw item inputs + the extraction it should produce."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    sat = today + timedelta(days=(5 - today.weekday()) % 7)
    if today.weekday() == 6:
        sat = today - timedelta(days=1)
    sun = sat + timedelta(days=1)
    tomorrow = today + timedelta(days=1)
    sat_show, sun_show = _at(sat, 19, 30), _at(sun, 16, 15)
    dep = _at(tomorrow, 6, 10)
    ago = lambda **kw: now - timedelta(**kw)  # noqa: E731

    return [
        {
            "file": ("pvr_ticket.png", "image/png", ticket_image("PVR Cinemas", "#c8102e", "The Last Monsoon",
                     "PVR Forum Mall, Koramangala", sat_show, "H7, H8", "PVR8823411")),
            "source": "whatsapp", "context": "Saturday movie with Riya", "created_at": ago(days=2),
            "ex": {"doc_type": "movie_ticket", "title": "The Last Monsoon – PVR Forum, Sat 7:30 PM",
                   "summary": "Movie ticket for 2 seats at PVR Forum Mall on Saturday evening.",
                   "tags": ["movie", "pvr", "weekend", "tickets"], "event_date": sat_show,
                   "fields": [("movie", "Movie", "The Last Monsoon"), ("theatre", "Theatre", "PVR Forum Mall, Koramangala"),
                              ("date", "Date", sat_show.strftime("%a, %d %b %Y")), ("time", "Time", "7:30 PM"),
                              ("seats", "Seats", "H7, H8"), ("booking_id", "Booking ID", "PVR8823411")]},
        },
        {
            "file": ("inox_ticket.png", "image/png", ticket_image("INOX", "#0b2a5b", "Kesari Nights",
                     "INOX Garuda Mall, MG Road", sun_show, "F11, F12", "INX5527310")),
            "source": "whatsapp", "context": None, "created_at": ago(days=1, hours=3),
            "ex": {"doc_type": "movie_ticket", "title": "Kesari Nights – INOX Garuda, Sun 4:15 PM",
                   "summary": "Movie ticket for 2 seats at INOX Garuda Mall on Sunday afternoon.",
                   "tags": ["movie", "inox", "weekend", "tickets"], "event_date": sun_show,
                   "fields": [("movie", "Movie", "Kesari Nights"), ("theatre", "Theatre", "INOX Garuda Mall, MG Road"),
                              ("date", "Date", sun_show.strftime("%a, %d %b %Y")), ("time", "Time", "4:15 PM"),
                              ("seats", "Seats", "F11, F12"), ("booking_id", "Booking ID", "INX5527310")]},
        },
        {
            "file": ("pan_card.png", "image/png", pan_image("RAHUL SHARMA", "SURESH SHARMA", "14/08/1994", "ABCPS1234K")),
            "source": "gallery", "context": "My PAN card", "created_at": ago(days=40),
            "ex": {"doc_type": "pan_card", "title": "PAN card – Rahul Sharma",
                   "summary": "Income Tax PAN card for Rahul Sharma.", "tags": ["pan", "id", "tax", "kyc"],
                   "fields": [("name", "Name", "Rahul Sharma"), ("father_name", "Father's name", "Suresh Sharma"),
                              ("dob", "Date of birth", "14/08/1994"), ("pan_number", "PAN", "ABCPS1234K", True)]},
        },
        {
            "text": "Beta, aate hue yeh le aana:\nAtta 5 kg\nToor dal 1 kg\nDoodh 2 packet\nTamatar 1 kg\nPyaaz 2 kg\nDahi\nHaldi\nBread",
            "source": "whatsapp", "context": "Mom sent this grocery list", "created_at": ago(hours=3),
            "ex": {"doc_type": "grocery_list", "title": "Grocery list from Mom",
                   "summary": "Mom's list of groceries to pick up on the way home.",
                   "tags": ["grocery", "mom", "shopping", "list"],
                   "checklist": ["Atta 5 kg", "Toor dal 1 kg", "Doodh 2 packet", "Tamatar 1 kg", "Pyaaz 2 kg",
                                 "Dahi", "Haldi", "Bread"],
                   "fields": [("from", "From", "Mom")]},
        },
        {
            "file": ("whiteboard.png", "image/png", whiteboard_image([
                "Q4 Metrics Review", "Activation metric: 38% -> target 50%", "Weekly active teams +12% WoW",
                "Churn metric flat at 3.1%", "North-star: docs shared per team", "Priya: dashboard by Friday",
                "Next review: 2 weeks"])),
            "source": "camera", "context": "Whiteboard from the metrics review meeting", "created_at": ago(days=2, hours=5),
            "ex": {"doc_type": "whiteboard", "title": "Q4 metrics review – whiteboard",
                   "summary": "Whiteboard from the Q4 metrics review covering activation, growth and churn.",
                   "tags": ["whiteboard", "meeting", "metrics", "q4"], "event_date": ago(days=2, hours=5),
                   "bullets": ["Activation metric at 38%, target 50%", "Weekly active teams up 12% week over week",
                               "Churn metric flat at 3.1%", "North-star metric: docs shared per team",
                               "Priya to ship the dashboard by Friday"],
                   "fields": [("meeting", "Meeting", "Q4 Metrics Review"), ("owner", "Action owner", "Priya")]},
        },
        {
            "file": ("indigo_eticket.pdf", "application/pdf", flight_ticket_pdf(
                "Rahul Sharma", "6E-512", "Bengaluru (BLR)", "New Delhi (DEL)", dep, "X7K2LM")),
            "source": "email", "context": "Flight to Delhi for the December trip", "created_at": ago(days=12),
            "ex": {"doc_type": "flight_ticket", "title": "IndiGo 6E-512 BLR → DEL e-ticket",
                   "summary": "IndiGo flight 6E-512 from Bengaluru to New Delhi.",
                   "tags": ["flight", "indigo", "travel", "delhi"], "event_date": dep,
                   "ref_ids": {"pnr": "X7K2LM", "flight_number": "6E-512"},
                   "fields": [("airline", "Airline", "IndiGo"), ("flight_number", "Flight", "6E-512"),
                              ("from", "From", "Bengaluru (BLR)"), ("to", "To", "New Delhi (DEL)"),
                              ("date", "Date", dep.strftime("%a, %d %b %Y")), ("departure_time", "Departure", "06:10"),
                              ("pnr", "PNR", "X7K2LM"), ("passenger", "Passenger", "Rahul Sharma")]},
        },
        {
            "file": ("boarding_pass.png", "image/png", boarding_pass_image(
                "SHARMA/RAHUL MR", "6E-512", "BLR", "DEL", dep, "14C", "22", dep - timedelta(minutes=40), "X7K2LM")),
            "source": "whatsapp", "context": None, "created_at": ago(hours=1),
            "ex": {"doc_type": "boarding_pass", "title": "Boarding pass – 6E-512 BLR → DEL, seat 14C",
                   "summary": "IndiGo boarding pass for flight 6E-512, seat 14C, gate 22.",
                   "tags": ["boarding pass", "flight", "indigo", "travel"], "event_date": dep,
                   "ref_ids": {"pnr": "X7K2LM", "flight_number": "6E-512"},
                   "fields": [("airline", "Airline", "IndiGo"), ("flight_number", "Flight", "6E-512"),
                              ("from", "From", "BLR"), ("to", "To", "DEL"), ("seat", "Seat", "14C"),
                              ("gate", "Gate", "22"), ("boarding_time", "Boarding", (dep - timedelta(minutes=40)).strftime("%H:%M")),
                              ("departure_time", "Departure", "06:10"), ("pnr", "PNR", "X7K2LM")]},
        },
        {
            "text": "Home WiFi\nNetwork: Sharma_Home_5G\nUsername: admin\nPassword: Monsoon@2026",
            "source": "manual", "context": "Home WiFi details", "created_at": ago(days=20),
            "ex": {"doc_type": "wifi", "title": "Home WiFi – Sharma_Home_5G",
                   "summary": "Network name and login for the home WiFi router.", "tags": ["wifi", "home", "password"],
                   "fields": [("network", "Network", "Sharma_Home_5G"), ("username", "Username", "admin"),
                              ("password", "Password", "Monsoon@2026", True)]},
        },
        # ── 10 unrelated items ──
        {
            "file": ("bescom_bill.png", "image/png", bill_image()),
            "source": "whatsapp", "context": None, "created_at": ago(days=6),
            "ex": {"doc_type": "bill", "title": "BESCOM electricity bill – ₹1,842", "summary": "October electricity bill.",
                   "tags": ["electricity", "bill", "bescom"], "event_date": _at(today + timedelta(days=10), 23, 59),
                   "fields": [("provider", "Provider", "BESCOM"), ("amount", "Amount", "₹1,842"), ("units", "Units", "286")]},
        },
        {
            "text": "Dr. Anjali Mehta, Apollo Clinic\nAmoxicillin 500 mg – 1 tab thrice daily x 5 days\nParacetamol 650 mg – SOS",
            "source": "whatsapp", "context": "Prescription for throat infection", "created_at": ago(days=9),
            "ex": {"doc_type": "prescription", "title": "Prescription – Dr. Anjali Mehta",
                   "summary": "Antibiotic course and fever medicine for a throat infection.",
                   "tags": ["health", "prescription", "doctor"],
                   "fields": [("doctor", "Doctor", "Dr. Anjali Mehta"), ("clinic", "Clinic", "Apollo Clinic"),
                              ("medicine", "Medicine", "Amoxicillin 500 mg, Paracetamol 650 mg")]},
        },
        {
            "url": "https://example.com/recipes/paneer-butter-masala",
            "source": "chrome", "context": "Try this for Sunday lunch", "created_at": ago(days=4),
            "ex": {"doc_type": "recipe", "title": "Paneer butter masala recipe", "summary": "Restaurant-style paneer butter masala.",
                   "tags": ["recipe", "paneer", "cooking"], "fields": [("dish", "Dish", "Paneer butter masala")]},
        },
        {
            "text": "Car insurance – ACKO\nPolicy no: ACK-MTR-88213\nVehicle: KA-03-MN-4521\nValid till: 18 Mar 2027",
            "source": "email", "context": None, "created_at": ago(days=60),
            "ex": {"doc_type": "insurance", "title": "ACKO car insurance – KA-03-MN-4521",
                   "summary": "Motor insurance policy valid till March 2027.", "tags": ["insurance", "car", "acko"],
                   "event_date": datetime(2027, 3, 18, 23, 59, tzinfo=now.tzinfo),
                   "fields": [("insurer", "Insurer", "ACKO"), ("policy_number", "Policy no.", "ACK-MTR-88213"),
                              ("vehicle", "Vehicle", "KA-03-MN-4521")]},
        },
        {
            "text": "Cult.fit membership receipt\nPlan: Elite 6 months\nAmount: Rs 11,999\nStart: 1 Nov 2026",
            "source": "email", "context": None, "created_at": ago(days=29),
            "ex": {"doc_type": "receipt", "title": "Cult.fit Elite membership receipt", "summary": "Six-month gym membership payment.",
                   "tags": ["gym", "fitness", "receipt"],
                   "fields": [("merchant", "Merchant", "Cult.fit"), ("plan", "Plan", "Elite 6 months"), ("amount", "Amount", "₹11,999")]},
        },
        {
            "text": "Dell XPS 14 warranty\nService tag: 7HX92K3\nWarranty until: 22 Aug 2028",
            "source": "manual", "context": "Laptop warranty", "created_at": ago(days=100),
            "ex": {"doc_type": "warranty", "title": "Dell XPS 14 warranty – till Aug 2028", "summary": "Laptop warranty details.",
                   "tags": ["warranty", "laptop", "dell"],
                   "fields": [("product", "Product", "Dell XPS 14"), ("service_tag", "Service tag", "7HX92K3"),
                              ("valid_till", "Valid till", "22 Aug 2028")]},
        },
        {
            "text": "You're invited! Ananya turns 7 🎈 Friday 5 PM at Fun City, Phoenix Mall. RSVP to Neha.",
            "source": "whatsapp", "context": None, "created_at": ago(days=3),
            "ex": {"doc_type": "invitation", "title": "Ananya's 7th birthday party – Fun City",
                   "summary": "Birthday party invitation for Friday 5 PM at Fun City, Phoenix Mall.",
                   "tags": ["birthday", "party", "kids"],
                   "event_date": _at(today + timedelta(days=(4 - today.weekday()) % 7), 17, 0),
                   "fields": [("host", "Host", "Neha"), ("venue", "Venue", "Fun City, Phoenix Mall")]},
        },
        {
            "text": "Books Arjun recommended: Project Hail Mary, The Psychology of Money, Sapiens",
            "source": "whatsapp", "context": None, "created_at": ago(days=15),
            "ex": {"doc_type": "note", "title": "Book recommendations from Arjun", "summary": "Three books Arjun suggested.",
                   "tags": ["books", "reading", "arjun"],
                   "checklist": ["Project Hail Mary", "The Psychology of Money", "Sapiens"],
                   "fields": [("from", "From", "Arjun")]},
        },
        {
            "text": "Truffles, Koramangala\n2x Classic burger, 1x Fries, 2x Cold coffee\nTotal: Rs 1,260",
            "source": "gallery", "context": "Team lunch – split with Vikram", "created_at": ago(days=7),
            "ex": {"doc_type": "receipt", "title": "Truffles restaurant bill – ₹1,260", "summary": "Team lunch bill to split with Vikram.",
                   "tags": ["food", "restaurant", "bill", "split"],
                   "fields": [("restaurant", "Restaurant", "Truffles, Koramangala"), ("total", "Total", "₹1,260")]},
        },
        {
            "text": "Aadhaar update appointment – Bangalore One centre, Jayanagar. Carry PAN and address proof.",
            "source": "manual", "context": None, "created_at": ago(days=18),
            "ex": {"doc_type": "note", "title": "Aadhaar update appointment – Jayanagar",
                   "summary": "Reminder to update Aadhaar address at Bangalore One, Jayanagar.",
                   "tags": ["aadhaar", "appointment", "documents"],
                   "fields": [("place", "Place", "Bangalore One, Jayanagar")]},
        },
    ]


def _fields(rows) -> list[dict]:
    return normalize_fields([{"key": r[0], "label": r[1], "value": r[2], "sensitive": len(r) > 3 and r[3]} for r in rows])


async def seed(db, user_id: str, reset: bool = True, process_with_ai: bool = False) -> list[str]:
    storage = get_storage()
    now = datetime.now(get_settings().tz)
    if reset:
        for coll in ("items", "item_chunks", "jobs", "sessions"):
            await db[coll].delete_many({"user_id": user_id} if coll != "jobs" else {})
    ids: list[str] = []
    for spec in demo_items(now):
        file_key = mime = filename = None
        size = None
        if "file" in spec:
            filename, mime, data = spec["file"]
            file_key = f"seed/{user_id}/{filename}"
            await storage.put(file_key, data, mime)
            size = len(data)
        kind = "link" if "url" in spec else ("text" if "text" in spec else ("pdf" if mime == "application/pdf" else "image"))
        item = new_item(user_id=user_id, kind=kind, source=spec["source"], context=spec["context"], file_key=file_key,
                        mime_type=mime, size_bytes=size, filename=filename, text=spec.get("text"), url=spec.get("url"))
        item["created_at"] = item["updated_at"] = spec["created_at"]
        if process_with_ai:
            await db.items.insert_one(item)
            await enqueue(db, item["_id"])
            ids.append(item["_id"])
            continue
        ex = spec["ex"]
        if kind == "image":
            thumb = make_thumbnail(data)
            item["thumbnail_key"] = f"thumbs/{item['_id']}.jpg"
            await storage.put(item["thumbnail_key"], thumb, "image/jpeg")
        item.update({
            "status": "ready", "doc_type": ex["doc_type"], "title": ex["title"], "summary": ex["summary"],
            "tags": ex["tags"], "event_date": ex.get("event_date"), "fields": _fields(ex.get("fields", [])),
            "checklist": [{"text": t, "done": False} for t in ex["checklist"]] if ex.get("checklist") else None,
            "bullets": ex.get("bullets"), "ref_ids": ex.get("ref_ids", {}),
            "extracted_text": spec.get("text") or "", "updated_at": utcnow(),
        })
        await db.items.insert_one(item)
        await link_supersedes(db, item)
        await write_chunks(db, item)
        ids.append(item["_id"])
    return ids
