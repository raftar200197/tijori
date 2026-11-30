from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from app.services.doctypes import type_fit
from app.services.scoring import pick_band, score_items
from app.services.understanding import Understanding

TZ = ZoneInfo("Asia/Kolkata")


def _dt(d):
    return datetime.combine(d, time(12, 0), tzinfo=TZ) if d else None


def inv(item_id, doc_type, event=None, saved=None, text=""):
    return {"id": item_id, "doc_type": doc_type, "title": text, "summary": text,
            "event_date": _dt(event), "created_at": _dt(saved), "fields": [], "tags": []}


def test_type_fit_values():
    assert type_fit("invoice", ["invoice"], []) == 1.0
    assert type_fit("receipt", ["invoice"], []) == 0.6
    assert type_fit("other", ["invoice"], []) == 0.5
    assert type_fit("pan_card", ["invoice"], []) == 0.0
    assert type_fit("insurance", ["vehicle_rc"], ["insurance"]) is None


def test_plumber_two_weeks_telugu():
    u = Understanding(text="…", parsed=True, doc_types=["invoice", "bill"], names=["plumber"], ask="show",
                      date_from=date(2026, 11, 9), date_to=date(2026, 11, 23), date_precision="approximate", date_refers="event")
    items = [inv("itm_ram", "invoice", event=date(2026, 11, 25), text="Ram Hardware shower HF gun plumbing"),
             inv("itm_uc", "other", event=date(2026, 11, 28), text="Urban Company geyser repair quote")]
    top = score_items(items, u, {"itm_uc": 0.69, "itm_ram": 0.66}, TZ)[0]
    assert top.item["id"] == "itm_ram" and top.score >= 80


def test_rc_never_returns_insurance():
    u = Understanding(text="bike RC", parsed=True, doc_types=["vehicle_rc"], not_types=["insurance"], ask="show")
    assert [s.item["id"] for s in score_items([inv("itm_ins", "insurance")], u, {"itm_ins": 0.8}, TZ)] == []


def test_geyser_bill_not_shower_invoice():
    u = Understanding(text="geyser repair bill", parsed=True, doc_types=["invoice", "bill"], names=["geyser"], ask="show")
    band, _ = pick_band(score_items([inv("itm_ram", "invoice", text="shower HF gun")], u, {"itm_ram": 0.7}, TZ))
    assert band == "low"


def test_saved_last_week_matches_saved_date():
    u = Understanding(text="…", parsed=True, doc_types=["offer"], names=["whole", "truth"], ask="fact",
                      date_from=date(2026, 11, 23), date_to=date(2026, 11, 29), date_precision="approximate", date_refers="saved")
    it = inv("itm_wt", "offer", saved=date(2026, 11, 25), text="The Whole Truth JUSTFORLOVE")
    assert score_items([it], u, {"itm_wt": 0.8}, TZ)[0].score >= 80


def test_booking_id_keyword():
    u = Understanding(text="TEAGFTB booking", parsed=True, ask="show")
    s = score_items([inv("a", "movie_ticket", text="TEAGFTB"), inv("b", "movie_ticket", text="W9Y2GKJ")], u, {"a": 0.6, "b": 0.6}, TZ)
    assert s[0].item["id"] == "a" and s[0].score - s[1].score >= 10


def test_empty_vault_low():
    assert pick_band(score_items([], Understanding(text="x", parsed=True, doc_types=["invoice"]), {}, TZ))[0] == "low"


def test_undated_item_is_neutral_not_capped():
    u = Understanding(text="invoice last week", parsed=True, doc_types=["invoice"], ask="show",
                      date_from=date(2026, 11, 23), date_to=date(2026, 11, 29), date_refers="event")
    assert score_items([inv("x", "invoice", text="invoice")], u, {"x": 0.85}, TZ)[0].score >= 80


def test_clear_date_miss_caps_at_45():
    u = Understanding(text="invoice last week", parsed=True, doc_types=["invoice"], ask="show",
                      date_from=date(2026, 11, 23), date_to=date(2026, 11, 29), date_precision="exact", date_refers="event")
    assert score_items([inv("x", "invoice", event=date(2026, 10, 1), text="invoice")], u, {"x": 0.85}, TZ)[0].score <= 45
