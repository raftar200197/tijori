from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.services.answers import limit_words
from app.services.items import normalize_fields
from app.services.scoring import Scored, pick_band
from app.services.sensitive import is_sensitive_field, mask
from app.services.understanding import detect_language, resolve_dates, understand_rules

MON = date(2026, 11, 30)


def test_dates():
    assert resolve_dates("saturday ki movie", MON) == (date(2026, 12, 5), date(2026, 12, 5))
    assert resolve_dates("is weekend", MON) == (date(2026, 12, 5), date(2026, 12, 6))
    assert resolve_dates("kal ki flight", MON) == (date(2026, 12, 1), date(2026, 12, 1))
    assert resolve_dates("kal kya bola tha", MON) == (date(2026, 11, 29), date(2026, 11, 29))
    assert resolve_dates("aaj", MON) == (MON, MON)
    assert resolve_dates("monday", MON) == (MON, MON)
    assert resolve_dates("next saturday", MON) == (date(2026, 12, 12), date(2026, 12, 12))
    sunday = date(2026, 12, 6)
    assert resolve_dates("this weekend", sunday) == (date(2026, 12, 5), date(2026, 12, 6))
    assert resolve_dates("pan card", MON) == (None, None)


def test_language():
    assert detect_language("Mera PAN number kya hai") == "hi-IN"
    assert detect_language("Show me the whiteboard notes") == "en-IN"
    assert detect_language("ನನ್ನ ಟಿಕೆಟ್") == "kn-IN"
    assert detect_language("నా టికెట్") == "te-IN"


def test_unclear():
    u = understand_rules("   ", datetime(2026, 11, 30, tzinfo=ZoneInfo("Asia/Kolkata")))
    assert u.unclear


def _s(score):
    return Scored(item={"id": str(score)}, score=score)


def test_bands():
    assert pick_band([_s(92), _s(60)])[0] == "high"
    assert pick_band([_s(92), _s(88)])[0] == "medium"
    assert pick_band([_s(70), _s(20)])[0] == "medium"
    assert pick_band([_s(45)])[0] == "low"
    assert pick_band([])[0] == "low"
    band, shown = pick_band([_s(90), _s(85), _s(84), _s(83)])
    assert band == "medium" and len(shown) == 3


def test_sensitive():
    assert is_sensitive_field("password", "Password", "x")
    assert is_sensitive_field("id", "ID", "ABCPS1234K")
    assert is_sensitive_field("number", "Number", "1234 5678 9012")
    assert not is_sensitive_field("seats", "Seats", "H7, H8")
    assert mask("ABCPS1234K") == "••••••234K"
    f = normalize_fields([{"key": "PAN Number", "value": "ABCPS1234K"}, {"key": "x", "value": None}])
    assert f == [{"key": "pan_number", "label": "Pan Number", "value": "ABCPS1234K", "sensitive": True}]


def test_limit_words():
    assert limit_words("a b c", 15) == "a b c"
    assert len(limit_words(" ".join(["w"] * 30)).split()) == 15


def test_resume_type():
    from app.services.understanding import detect_doc_types
    assert detect_doc_types("Priyanka ka CV dikhao") == ["resume"]
    assert detect_doc_types("show me the resume") == ["resume"]
    assert detect_doc_types("biodata bhejo") == ["resume"]


def test_job_posting_type():
    from app.services.understanding import detect_doc_types
    assert detect_doc_types("DoorDash job post") == ["job_posting"]
    assert detect_doc_types("LinkedIn wali job opening") == ["job_posting"]
    assert detect_doc_types("Priyanka ka CV dikhao") == ["resume"]


def test_new_types_rules_and_aliases():
    from app.services.doctypes import normalize
    from app.services.understanding import detect_doc_types
    assert detect_doc_types("plumbing ka bill dikhao")[:1] == ["invoice"]
    assert detect_doc_types("income tax challan")[0] == "tax_challan"
    assert detect_doc_types("kitna tax bhara tha") == ["tax_challan"]
    assert detect_doc_types("bike insurance policy")[0] == "insurance"
    assert detect_doc_types("5 Nov ke train options")[0] == "train_search"
    assert detect_doc_types("Train ticket dikhao") == ["train_ticket"]  # demo: never search results
    assert normalize("Tax Invoice") == "invoice" and normalize("job-opening") == "job_posting"
    assert normalize("made_up_type") == "other" and normalize(None) == "other"


def test_drop_invented_dates():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from app.services.worker import drop_invented_dates
    now = datetime(2026, 11, 30, 10, tzinfo=ZoneInfo("Asia/Kolkata"))
    ex = {"fields": [{"key": "written_on", "value": "30 Nov 2026"}, {"key": "topic", "value": "Mom Test"},
                     {"key": "date", "value": "Wed, 25 Nov 2026"}]}
    out = drop_invented_dates(ex, "Notes - Mom test\n1. ask about their lives", now)
    assert [f["key"] for f in out["fields"]] == ["topic", "date"]
    assert drop_invented_dates(ex, "Meeting on 30 Nov 2026", now) == ex  # stated in the text: keep
    assert drop_invented_dates(ex, None, now) == ex  # images: nothing to check against


def test_offer_type():
    from app.services.understanding import detect_doc_types
    assert detect_doc_types("Puma sale kab tak hai") == ["offer"]
    assert detect_doc_types("Whole Truth ka coupon code") == ["offer"]


def test_link_facts():
    from app.services.worker import link_facts
    f = link_facts("https://in.bookmyshow.com/booking-details?bookingID=TEAGFTB&transactionID=5291474857")
    assert "in.bookmyshow.com" in f and "bookingID=TEAGFTB" in f


def test_relative_week_and_month_phrases():
    mon = date(2026, 11, 30)
    assert resolve_dates("Show last wk's movie tkts", mon) == (date(2026, 11, 23), date(2026, 11, 29))
    assert resolve_dates("UC bill of last week", mon) == (date(2026, 11, 23), date(2026, 11, 29))
    assert resolve_dates("plumber's bill we repaired a couple of wks back", mon) == (date(2026, 11, 2), date(2026, 11, 27))
    assert resolve_dates("2 weeks ago", mon) == (date(2026, 11, 12), date(2026, 11, 20))
    assert resolve_dates("this month", mon) == (date(2026, 11, 1), mon)
    assert resolve_dates("last month", mon) == (date(2026, 10, 1), date(2026, 10, 31))
    assert resolve_dates("last saturday", mon) == (date(2026, 11, 28), date(2026, 11, 28))


def test_templates_cover_ten_languages():
    from zoneinfo import ZoneInfo
    from app.services.answers import template_answer
    tz = ZoneInfo("Asia/Kolkata")
    item = {"doc_type": "invoice", "title": "Ram Hardware invoice", "fields": []}
    for lang in ("en-IN", "hi-IN", "mr-IN", "bn-IN", "gu-IN", "pa-IN", "ta-IN", "te-IN", "kn-IN", "ml-IN"):
        for band, results, reason in (("high", [item], None), ("medium", [item, item], None), ("low", [], "no_items_of_type"),
                                      ("low", [], "unclear_speech")):
            out = template_answer(band, lang, results, reason, "invoice", tz)
            assert out and "{" not in out, (lang, band)


def test_fact_answer_fallback():
    from app.services.answers import fact_answer
    it = {"fields": [{"key": "current_work", "label": "Current work", "value": "AI Consultant, Middle East"},
                     {"key": "past_companies", "label": "Past companies", "value": "HighLevel, xAI, Zomato"},
                     {"key": "pan", "label": "PAN", "value": "ABCPS1234K", "sensitive": True}]}
    assert fact_answer("Where does Aayush work now?", it) == "Current work: AI Consultant, Middle East."
    assert "xAI" in fact_answer("Which companies has he worked at?", it)
    assert fact_answer("What's my PAN?", it) is None  # sensitive: never put in an answer
    assert fact_answer("show his website", it) is None
