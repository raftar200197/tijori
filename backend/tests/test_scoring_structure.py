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
    assert type_fit("receipt", ["invoice"], []) == 0.9
    assert type_fit("invoice", ["bill", "receipt"], []) == 0.9
    assert type_fit("flight_ticket", ["boarding_pass"], []) == 0.6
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


def test_multiword_name_hits():
    u = Understanding(text="the whole truth code", parsed=True, doc_types=["offer"], names=["The Whole Truth"], ask="fact")
    s = score_items([inv("wt", "offer", text="The Whole Truth JUSTFORLOVE")], u, {"wt": 0.8}, TZ)
    assert pick_band(s)[0] == "high"


def test_multiword_name_words_not_adjacent():
    u = Understanding(text="x", parsed=True, doc_types=["invoice"], names=["Ram Hardware"], ask="show")
    s = score_items([inv("r", "invoice", text="Hardware shop run by Ram")], u, {"r": 0.7}, TZ)
    assert s[0].name_hit


def test_name_never_revives_excluded_type():
    u = Understanding(text="x", parsed=True, doc_types=["vehicle_rc"], not_types=["insurance"], names=["Bajaj"], ask="show")
    assert score_items([inv("i", "insurance", text="Bajaj policy")], u, {"i": 0.9}, TZ) == []


def test_cross_script_name_skips_penalty_when_meaning_matches():
    u = Understanding(text="x", parsed=True, doc_types=["invoice"], names=["అర్బన్"], ask="show")
    assert score_items([inv("u", "invoice", text="Urban Company")], u, {"u": 0.9}, TZ)[0].score >= 80


def test_date_digits_are_not_id_keywords():
    u = Understanding(text="invoice from 25 Nov", parsed=True, doc_types=["invoice"], ask="show",
                      date_from=date(2026, 11, 25), date_to=date(2026, 11, 25), date_precision="exact", date_refers="event")
    s = score_items([inv("x", "invoice", event=date(2026, 10, 3), text="invoice 25 units")], u, {"x": 0.9}, TZ)
    assert pick_band(s)[0] == "low"


def test_id_bonus_cannot_lift_capped_item():
    u = Understanding(text="invoice AB12CD", parsed=True, doc_types=["invoice"], ask="show",
                      date_from=date(2026, 11, 25), date_to=date(2026, 11, 25), date_precision="exact", date_refers="event")
    s = score_items([inv("x", "invoice", event=date(2026, 10, 3), text="invoice AB12CD")], u, {"x": 0.9}, TZ)
    assert s[0].score <= 45


def test_approximate_window_boundary():
    u = Understanding(text="x", parsed=True, doc_types=["invoice"], date_from=date(2026, 11, 9), date_to=date(2026, 11, 23),
                      date_precision="approximate", date_refers="event")
    ok, miss = inv("ok", "invoice", event=date(2026, 11, 30)), inv("miss", "invoice", event=date(2026, 12, 1))
    by = {s.item["id"]: s.score for s in score_items([ok, miss], u, {"ok": 0.85, "miss": 0.85}, TZ)}
    assert by["ok"] >= 80 and by["miss"] <= 45


def test_short_name_is_a_whole_word_not_a_substring():
    u = Understanding(text="ENE movie", parsed=True, doc_types=["movie_ticket"], names=["ENE"], ask="show")
    s = score_items([inv("ene", "movie_ticket", text="ENE Repeat PVR"),
                     inv("ram", "movie_ticket", text="Ramayana generated ticket")], u, {"ene": 0.8, "ram": 0.7}, TZ)
    by = {x.item["id"]: x for x in s}
    assert by["ene"].name_hit and not by["ram"].name_hit


def test_name_word_does_not_match_a_shorter_unrelated_word():
    u = Understanding(text="linkedin jobs", parsed=True, doc_types=["job_posting"], names=["LinkedIn"], ask="show")
    s = score_items([inv("m", "movie_ticket", text="ticket link here"), inv("p", "invoice", text="plumbers bill")],
                    u, {}, TZ)
    assert not any(x.name_hit for x in s)
    u2 = Understanding(text="plumber bill", parsed=True, doc_types=["invoice"], names=["plumber"], ask="show")
    assert score_items([inv("p", "invoice", text="plumbers bill")], u2, {}, TZ)[0].name_hit


def test_meaning_cannot_vouch_when_another_item_has_the_name():
    u = Understanding(text="ENE movie time", parsed=True, doc_types=["movie_ticket"], names=["ENE"], ask="fact")
    s = score_items([inv("ene", "movie_ticket", text="ENE Repeat PVR"), inv("ram", "movie_ticket", text="Ramayana")],
                    u, {"ene": 0.8, "ram": 0.75}, TZ)
    assert pick_band(s) == ("high", [s[0]]) and s[0].item["id"] == "ene"


def test_either_date_uses_the_items_own_date_before_the_saved_date():
    u = Understanding(text="last week's movie tickets", parsed=True, doc_types=["movie_ticket"], ask="show",
                      date_from=date(2026, 11, 23), date_to=date(2026, 11, 29), date_precision="approximate",
                      date_refers="either")
    new = inv("new", "movie_ticket", event=date(2026, 11, 24), saved=date(2026, 11, 30))
    old = inv("old", "movie_ticket", event=date(2026, 11, 15), saved=date(2026, 11, 30))
    undated = inv("nodate", "movie_ticket", saved=date(2026, 11, 25))
    by = {s.item["id"]: s.score for s in score_items([new, old, undated], u, {}, TZ)}
    assert by["new"] >= 80 and by["old"] <= 45 and by["nodate"] >= 80


def test_name_does_not_lift_another_kind_when_the_asked_kind_has_it():
    u = Understanding(text="LinkedIn job posts", parsed=True, doc_types=["job_posting"], names=["LinkedIn"], ask="list")
    s = score_items([inv("job", "job_posting", text="PM role via LinkedIn"),
                     inv("site", "website", text="portfolio, find me on LinkedIn")], u, {}, TZ)
    by = {x.item["id"]: x.score for x in s}
    assert by["job"] >= 80 and by["site"] < 50
    # A wrong type guess is still rescued when only another kind carries the name and the meaning agrees.
    s2 = score_items([inv("site", "website", text="portfolio, find me on LinkedIn")], u, {"site": 0.8}, TZ)
    assert s2[0].score >= 50


def test_subject_word_alone_does_not_turn_insurance_into_an_rc():
    u = Understanding(text="bike RC number", parsed=True, doc_types=["vehicle_rc"], names=["bike"], ask="fact")
    s = score_items([inv("ins", "insurance", text="KTM bike insurance policy")], u, {"ins": 0.66}, TZ)
    assert pick_band(s)[0] == "low"
