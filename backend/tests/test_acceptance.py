"""The 8 demo acceptance queries from the spec, run against the seed data with the
rule-based understanding (no network, no database)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.seed import _fields, demo_items
from app.services.answers import safe_speakable, template_answer
from app.services.items import ref_keys
from app.services.scoring import pick_band, score_items
from app.services.understanding import understand_rules

TZ = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 11, 30, 10, 0, tzinfo=TZ)  # a Monday


def seed_views(now=NOW):
    views = []
    for i, spec in enumerate(demo_items(now)):
        ex = spec["ex"]
        views.append({
            "id": f"itm_{i}", "_id": f"itm_{i}", "doc_type": ex["doc_type"], "title": ex["title"],
            "summary": ex["summary"], "tags": ex["tags"], "event_date": ex.get("event_date"),
            "fields": _fields(ex.get("fields", [])), "context": spec["context"], "source": spec["source"],
            "checklist": [{"text": t, "done": False} for t in ex["checklist"]] if ex.get("checklist") else None,
            "bullets": ex.get("bullets"), "ref_ids": ex.get("ref_ids", {}), "superseded_by": None,
        })
    bp = next(v for v in views if v["doc_type"] == "boarding_pass")
    for v in views:
        if v["doc_type"] == "flight_ticket" and ref_keys(v) & ref_keys(bp):
            v["superseded_by"] = bp["id"]
    return views


def run(q, now=NOW):
    u = understand_rules(q, now)
    scored = score_items(seed_views(now), u, {}, TZ)
    band, shown = pick_band(scored)
    return u, scored, band, shown


def test_weekend_movie_asks_which_one():
    u, scored, band, shown = run("Is weekend ki movie ka ticket dikhao")
    assert band == "medium"
    theatres = {next(f["value"] for f in s.item["fields"] if f["key"] == "theatre").split()[0] for s in shown}
    assert theatres == {"PVR", "INOX"}
    ans = template_answer(band, u.language, [s.item for s in shown], None, u.doc_types[0], TZ)
    assert "Saturday PVR" in ans and "Sunday INOX" in ans and " ya " in ans


def test_saturday_movie_is_high_confidence():
    _, scored, band, shown = run("Saturday ki movie ticket")
    assert band == "high"
    assert "PVR" in shown[0].item["title"]
    assert scored[0].score >= 80 and scored[0].score - scored[1].score >= 10


def test_pan_is_shown_never_spoken():
    u, _, band, shown = run("Mera PAN number kya hai")
    assert band == "high" and shown[0].item["doc_type"] == "pan_card"
    ans = template_answer(band, u.language, [shown[0].item], None, "pan_card", TZ)
    assert "ABCPS1234K" not in ans
    assert safe_speakable("Your PAN is ABCPS1234K", [shown[0].item]) == ""


def test_grocery_list_is_read_aloud():
    u, _, band, shown = run("Mom ne grocery mein kya bola tha")
    assert band == "high" and shown[0].item["doc_type"] == "grocery_list"
    ans = template_answer(band, u.language, [shown[0].item], None, "grocery_list", TZ)
    assert "Atta" in ans and len(ans.split()) <= 15


def test_whiteboard_metric_notes():
    _, _, band, shown = run("Show me the whiteboard notes on the metric")
    assert band == "high" and shown[0].item["doc_type"] == "whiteboard"
    assert shown[0].item["bullets"]


def test_boarding_pass_beats_original_ticket():
    _, scored, band, shown = run("Kal ki flight ka boarding pass")
    assert band == "high" and shown[0].item["doc_type"] == "boarding_pass"
    ticket = next(s for s in scored if s.item["doc_type"] == "flight_ticket")
    assert shown[0].score - ticket.score >= 10


def test_flight_ticket_query_still_finds_ticket():
    _, _, _, shown = run("flight ticket dikhao")
    assert shown[0].item["doc_type"] == "flight_ticket"


def test_wifi_password_displayed_not_spoken():
    u, _, band, shown = run("WiFi password kya hai")
    assert band == "high" and shown[0].item["doc_type"] == "wifi"
    pw = next(f for f in shown[0].item["fields"] if f["key"] == "password")
    assert pw["sensitive"]
    ans = template_answer(band, u.language, [shown[0].item], None, "wifi", TZ)
    assert "Monsoon@2026" not in ans


def test_train_ticket_explains_none_saved():
    u, _, band, _ = run("Train ticket dikhao")
    assert band == "low"
    assert u.doc_types == ["train_ticket"]
    assert not any(v["doc_type"] == "train_ticket" for v in seed_views())
    ans = template_answer("low", u.language, [], "no_items_of_type", "train_ticket", TZ)
    assert ans == "Koi train ticket save nahi hai."


@pytest.mark.parametrize("q", [
    "Is weekend ki movie ka ticket dikhao", "Saturday ki movie ticket", "Mera PAN number kya hai",
    "Mom ne grocery mein kya bola tha", "Show me the whiteboard notes on the metric",
    "Kal ki flight ka boarding pass", "WiFi password kya hai", "Train ticket dikhao",
])
def test_answers_are_15_words_or_fewer(q):
    u, _, band, shown = run(q)
    ans = template_answer(band, u.language, [s.item for s in shown], "no_items_of_type",
                          u.doc_types[0] if u.doc_types else None, TZ)
    assert len(ans.split()) <= 15


def test_native_script_boarding_pass():
    _, _, band, shown = run("నా ఫ్లైట్ బోర్డింగ్ పాస్ చూపించు")
    assert band == "high" and shown[0].item["doc_type"] == "boarding_pass"


def test_grocery_answer_never_cuts_an_item():
    u, _, band, shown = run("Mom ne grocery mein kya bola tha")
    ans = template_answer(band, u.language, [shown[0].item], None, "grocery_list", TZ)
    listed = ans.split(":", 1)[1].rstrip(".").split(", ")
    assert all(x.strip() in [c["text"] for c in shown[0].item["checklist"]] for x in listed)


def test_plural_grammar():
    u, _, band, shown = run("Show me the whiteboard notes on the metric")
    assert template_answer(band, u.language, [shown[0].item], None, None, TZ) == "Here are your whiteboard notes."


def test_weekend_choice_ignores_undated_tickets():
    views = seed_views()
    views.append({"id": "itm_undated", "doc_type": "movie_ticket", "title": "Movie booking details on BookMyShow",
                  "summary": "", "tags": ["movie"], "event_date": None, "context": None, "source": "whatsapp",
                  "fields": [{"key": "booking_id", "label": "Booking", "value": "TEAGFTB", "sensitive": False}],
                  "checklist": None, "bullets": None, "superseded_by": None})
    u = understand_rules("Is weekend ki movie ka ticket dikhao", NOW)
    band, shown = pick_band(score_items(views, u, {}, TZ))
    assert band == "medium" and [s.item["id"] for s in shown] != [] and "itm_undated" not in [s.item["id"] for s in shown]
    assert len(shown) == 2


def test_named_item_beats_guessed_type_and_date():
    """'Last week Whole Truth code pampinchanu kada …': the coupon has no date and isn't a bill, but it is
    the only item carrying the name the user said; an invoice dated last week must not win."""
    from datetime import timedelta
    views = seed_views()
    views.append({"id": "itm_wt", "doc_type": "offer", "title": "Discount offer from The Whole Truth with code JUSTFORLOVE",
                  "summary": "Coupon code for the next purchase.", "tags": ["coupon", "discount"], "event_date": None,
                  "created_at": NOW, "context": None, "source": "whatsapp",
                  "fields": [{"key": "brand", "label": "Brand", "value": "The Whole Truth", "sensitive": False},
                             {"key": "coupon_code", "label": "Coupon code", "value": "JUSTFORLOVE", "sensitive": False}],
                  "checklist": None, "bullets": None, "superseded_by": None})
    views.append({"id": "itm_inv", "doc_type": "invoice", "title": "Ram Hardware invoice", "summary": "", "tags": ["invoice"],
                  "event_date": NOW - timedelta(days=5), "context": None, "source": "whatsapp", "fields": [],
                  "checklist": None, "bullets": None, "superseded_by": None})
    u = understand_rules("Last week Whole Truth code pampinchanu kada, aa Whole Truth edo adi chudagala okasari", NOW)
    band, shown = pick_band(score_items(views, u, {}, TZ))
    assert band == "high" and shown[0].item["id"] == "itm_wt"
