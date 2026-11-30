import asyncio
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

from app.ai import gemini
from app.services import retrieval
from app.services.retrieval import rank
from app.services.understanding import Understanding
from tests.test_acceptance import TZ, seed_views


def test_unclear_skips_parse(monkeypatch):
    called = []
    monkeypatch.setattr(gemini, "parse_query", lambda **k: called.append(1))
    out = asyncio.run(retrieval.understand("   ", None))
    assert out.unclear and not called


def test_rank_contract_bands():
    u = Understanding(text="weekend movie", parsed=True, doc_types=["movie_ticket"], ask="show",
                      date_from=date(2026, 12, 5), date_to=date(2026, 12, 6), date_precision="exact", date_refers="event")
    band, shown = rank(seed_views(), u, {}, TZ)
    assert band == "medium" and len(shown) == 2


def test_rank_list_ask_caps_at_three():
    u = Understanding(text="all my tickets", parsed=True,
                      doc_types=["movie_ticket", "flight_ticket", "boarding_pass"], ask="list")
    band, shown = rank(seed_views(), u, {}, TZ)
    assert band == "medium" and 1 < len(shown) <= 3


def _parse_with(monkeypatch, parse, seen=None):
    async def fake(**k):
        if seen is not None:
            seen.append(k)
        return parse
    monkeypatch.setattr(gemini, "available", lambda: True)
    monkeypatch.setattr(gemini, "parse_query", fake)


def test_parsed_language_is_clamped(monkeypatch):
    _parse_with(monkeypatch, {"types": ["movie_ticket"], "language": "xx-YY", "ask": "show"})
    u = asyncio.run(retrieval.understand("mera movie ticket", None))
    assert u.language == "en-IN" or u.language == "hi-IN"
    u = asyncio.run(retrieval.understand("mera movie ticket", "ta-IN"))
    assert u.language == "ta-IN"
    _parse_with(monkeypatch, {"types": ["movie_ticket"], "language": "ta-IN", "ask": "show"})
    assert asyncio.run(retrieval.understand("movie ticket", None)).language == "ta-IN"


def test_conversation_passed_and_escaped(monkeypatch):
    seen = []
    _parse_with(monkeypatch, {"types": ["movie_ticket"], "ask": "show"}, seen)
    conv = [{"query": "a", "reply": "b"}]
    asyncio.run(retrieval.understand("movie ticket", None, conv))
    assert seen[0]["conversation"] == conv


def test_parse_prompt_escapes_and_caps_conversation(monkeypatch):
    captured = {}

    async def fake_json(parts, **k):
        captured["p"] = parts[0]
        return {}
    monkeypatch.setattr(gemini, "_generate_json", fake_json)
    conv = [{"query": 'q"x', "reply": 'r"' + "z" * 1000}]
    asyncio.run(gemini.parse_query(text="t", now=datetime(2026, 11, 30, tzinfo=TZ), language_hint=None,
                                   conversation=conv))
    p = captured["p"]
    assert 'q"x' not in p and "q'x" in p and "z" * 301 not in p


def test_empty_query_run_query(monkeypatch):
    db = MagicMock()
    db.items.count_documents = AsyncMock(return_value=0)
    db.sessions.insert_one = AsyncMock()
    vec = AsyncMock()
    monkeypatch.setattr(retrieval, "vector_scores", vec)
    out = asyncio.run(retrieval.run_query(db, "u1", "  ", None, None))
    assert out["band"] == "low" and out["reason"] == "unclear_speech"
    vec.assert_not_called()


def _item(item_id, doc_type, fields=(), text=""):
    return {"id": item_id, "doc_type": doc_type, "title": text, "summary": text, "event_date": None,
            "created_at": None, "tags": [], "fields": [{"key": k, "label": k, "value": v, "sensitive": k == "pan"}
                                                       for k, v in fields]}


def test_pan_fact_found_in_another_document_even_when_a_catch_all_scores_medium():
    """'What's my PAN number?' with no PAN card: the challan holding a `pan` field answers it, even though a
    catch-all note would otherwise reach medium on type fit alone (the parsed path)."""
    items = [_item("note", "note", text="PAN number notes on the mom test"),
             _item("challan", "tax_challan", [("pan", "ABCDE1234F"), ("challan_no", "02145")], "Income tax challan")]
    u = Understanding(text="What's my PAN number?", parsed=True, doc_types=["pan_card"], ask="fact",
                      fact_wanted="pan_number")
    band, shown = retrieval.fact_holders(items, u, TZ)
    assert band == "high" and [s.item["id"] for s in shown] == ["challan"]
    # Native-script query: no English word to match, the parsed fact name still finds the field.
    u.text = "मेरा पैन नंबर क्या है?"
    assert retrieval.fact_holders(items, u, TZ)[1][0].item["id"] == "challan"


def test_fact_holders_skipped_when_the_asked_type_exists():
    items = [_item("card", "pan_card", [("pan", "X")]), _item("challan", "tax_challan", [("pan", "X")])]
    u = Understanding(text="my PAN number", parsed=True, doc_types=["pan_card"], ask="fact", fact_wanted="pan_number")
    assert retrieval.fact_holders(items, u, TZ) is None
    assert retrieval.fact_holders([_item("n", "note")], u, TZ) is None


def test_parse_prompt_spells_out_calendar_weeks_and_unwraps_list(monkeypatch):
    captured = {}

    async def fake_json(parts, **k):
        captured["p"] = parts[0]
        return [{"ask": "show", "types": ["movie_ticket"]}]
    monkeypatch.setattr(gemini, "_generate_json", fake_json)
    out = asyncio.run(gemini.parse_query(text="last wk movie", now=datetime(2026, 11, 30, 10, tzinfo=TZ),
                                         language_hint=None, conversation=[]))
    assert out == {"ask": "show", "types": ["movie_ticket"]}
    assert "last week 2026-11-23..2026-11-29" in captured["p"]
    assert "this weekend 2026-12-05..2026-12-06" in gemini.date_anchors(date(2026, 12, 6))


def test_fact_holders_skipped_when_a_same_kind_item_exists():
    """'When did I get my geyser repaired? There should be a bill' (types bill/receipt, fact 'date'): the vault
    has an invoice, so the asked kind exists; movie tickets with a `date` field must not be offered instead."""
    items = [_item("inv", "invoice", [("date", "24 Nov")], "shower repair invoice"),
             _item("mov", "movie_ticket", [("date", "15 Nov")], "Ramayana")]
    u = Understanding(text="When did I get my geyser repaired", parsed=True, doc_types=["bill", "receipt"],
                      ask="fact", fact_wanted="date", names=["geyser"])
    assert retrieval.fact_holders(items, u, TZ) is None


def test_generic_fact_field_never_stands_in_for_a_missing_type():
    items = [_item("mov", "movie_ticket", [("time", "10:10 PM")], "ENE Repeat")]
    u = Understanding(text="What time is my bus?", parsed=True, doc_types=["bus_ticket"], ask="fact", fact_wanted="time")
    assert retrieval.fact_holders(items, u, TZ) is None
