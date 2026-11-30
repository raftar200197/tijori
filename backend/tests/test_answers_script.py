from zoneinfo import ZoneInfo

from app.services.answers import needs_llm_answer, safe_speakable, template_answer, T, tmpl
from app.services.understanding import Understanding, detect_script

TZ = ZoneInfo("Asia/Kolkata")


def test_devanagari_hindi_template():
    out = template_answer("high", "hi-IN", [{"doc_type": "invoice", "title": "Ram", "fields": []}], None, "invoice", TZ, script="Deva")
    assert detect_script(out) == "Deva"


def test_devanagari_covers_every_key():
    for key in T:
        assert detect_script(tmpl(key, "hi-IN", "Deva")) == "Deva", key
    assert tmpl("high", "hi-IN") == T["high"]["hi-IN"]


def test_fact_from_fact_wanted():
    it = {"doc_type": "insurance", "fields": [{"key": "policy_number", "label": "Policy number", "value": "DBCR10635575059/00"}]}
    assert "DBCR10635575059/00" in template_answer("high", "ta-IN", [it], None, None, TZ, script="Taml", fact_wanted="policy_number")


def test_sensitive_fact_never_in_answer():
    it = {"doc_type": "pan_card", "fields": [{"key": "pan", "label": "PAN", "value": "ABCPS1234K", "sensitive": True}]}
    out = template_answer("high", "hi-IN", [it], None, "pan_card", TZ, script="Latn", fact_wanted="pan")
    assert "ABCPS1234K" not in out and safe_speakable(out, [it]) == out


def test_llm_only_when_needed():
    top = {"fields": [{"key": "valid_till", "value": "Mon, 30 Nov 2026"}]}
    assert needs_llm_answer(Understanding(text="", ask="status"), "high", top)
    assert not needs_llm_answer(Understanding(text="", ask="fact", fact_wanted="valid_till"), "high", top)
    assert not needs_llm_answer(Understanding(text="", ask="show"), "medium", top)
    assert needs_llm_answer(Understanding(text="", ask="fact"), "high", top)


def test_fact_key_spelling_variants_need_no_llm_call():
    from app.services.answers import fact_key_matches
    assert fact_key_matches("pan", "pan_number") and fact_key_matches("challan_no", "challan number")
    assert not fact_key_matches("policy_expiry", "policy_number") and not fact_key_matches("pan", None)
    top = {"fields": [{"key": "challan_no", "value": "02145"}]}
    assert not needs_llm_answer(Understanding(text="", ask="fact", fact_wanted="challan_number"), "high", top)
    assert "02145" in template_answer("high", "en-IN", [top], None, None, TZ, fact_wanted="challan_number")
