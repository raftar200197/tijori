import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.ai import gemini
from app.services import retrieval
from app.services.understanding import understanding_from_parse

NOW = datetime(2026, 11, 30, 10, tzinfo=ZoneInfo("Asia/Kolkata"))


def test_parse_maps_to_understanding():
    p = {"language": "te-IN", "script": "Telu", "ask": "show", "types": ["invoice", "Bill"], "not_types": [],
         "date": {"from": "2026-11-09", "to": "2026-11-23", "precision": "approximate", "refers_to": "event"},
         "names": ["plumber"], "fact_wanted": None, "unclear": False}
    u = understanding_from_parse("రెండు వారాల క్రితం plumber bill", p, None, "Telu")
    assert u.doc_types == ["invoice", "bill"] and u.date_precision == "approximate" and u.date_refers == "event"
    assert u.date_from == date(2026, 11, 9) and u.names == ["plumber"] and u.parsed and u.language == "te-IN"
    assert u.entities == ["plumber"] and u.search_text == "రెండు వారాల క్రితం plumber bill"


def test_parse_validation_drops_bad_values():
    p = {"types": ["spaceship", "other"], "date": {"from": "yesterday", "precision": "fuzzy"}, "ask": "dance", "names": []}
    assert understanding_from_parse("x", p, None, "Latn") is None


def test_parse_validation_keeps_partial():
    u = understanding_from_parse("RC", {"types": ["vehicle_rc"], "not_types": ["insurance"], "ask": "show"}, None, "Latn")
    assert u.doc_types == ["vehicle_rc"] and u.not_types == ["insurance"] and u.date_from is None


def test_voice_language_hint_wins():
    u = understanding_from_parse("q", {"language": "hi-IN", "types": ["offer"], "ask": "fact"}, "te-IN", "Latn")
    assert u.language == "te-IN"


def test_understand_falls_back_on_parse_failure(monkeypatch):
    async def boom(**k):
        raise gemini.GeminiUnavailable("429")
    monkeypatch.setattr(gemini, "parse_query", boom)
    monkeypatch.setattr(gemini, "available", lambda: True)
    u = asyncio.run(retrieval.understand("Kal ki flight ka boarding pass", "hi-IN"))
    assert not u.parsed and u.doc_types[0] == "boarding_pass"


def test_understand_uses_parse(monkeypatch):
    seen = {}

    async def fake(**k):
        seen.update(k)
        return {"types": ["offer"], "ask": "show", "names": ["zomato"]}
    monkeypatch.setattr(gemini, "parse_query", fake)
    monkeypatch.setattr(gemini, "available", lambda: True)
    u = asyncio.run(retrieval.understand("zomato coupon", None, [{"query": "a", "reply": "b"}]))
    assert u.parsed and u.doc_types == ["offer"] and u.names == ["zomato"]
    assert seen["conversation"] == [{"query": "a", "reply": "b"}]


def test_understand_empty_skips_parse(monkeypatch):
    async def boom(**k):
        raise AssertionError("no parse call")
    monkeypatch.setattr(gemini, "parse_query", boom)
    monkeypatch.setattr(gemini, "available", lambda: True)
    assert asyncio.run(retrieval.understand("   ", None)).unclear
