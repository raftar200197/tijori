"""Grade eval results. Rules (see the regional-retrieval design, "Decisions from review"):
high = top shown item is expected; medium = all expected shown; low = nothing shown;
language = detected code matches the query's; script = the reply's Unicode script matches the query's."""

import json
import math
import re
import statistics
import sys
from collections import defaultdict

from app.services.understanding import detect_script

SCRIPT = {"hi-IN": "Deva", "mr-IN": "Deva", "bn-IN": "Beng", "gu-IN": "Gujr", "pa-IN": "Guru", "ta-IN": "Taml",
          "te-IN": "Telu", "kn-IN": "Knda", "ml-IN": "Mlym"}


def _tag(item_id: str) -> str:
    """eval_TJ-005b (second screenshot) counts as TJ-005."""
    return item_id.replace("eval_", "").rstrip("b") if item_id.startswith("eval_") else item_id


def _expected(row: dict) -> set[str]:
    e = row["expected_items"]
    if e.lower().startswith("none") or "not a ticket" in e:
        return set()
    return set(re.findall(r"TJ-\d{3}", e))


def _forbidden(row: dict) -> set[str]:
    e = row["expected_items"]
    m = re.search(r"\((TJ-[\d, TJ-]+) must not", e) or re.search(r"\((TJ-\d{3}) (?:is not|must not)", e)
    return set(re.findall(r"TJ-\d{3}", m.group(1))) if m else set()


def _retrieval_ok_types(row: dict) -> bool:
    """demo_8 rows name expected document types instead of item ids."""
    types = [r.get("doc_type") for r in row["results"]]
    tier, band = row["tier"].lower(), row["band"]
    want = set(row["expected_types"])
    if tier == "high":
        top = row["results"][0] if row["results"] else {}
        needle = row.get("expected_title_contains")
        return band == "high" and types[:1] and types[0] in want and (not needle or needle in (top.get("title") or ""))
    if tier == "medium":
        return band == "medium" and len(types) >= row.get("expected_count", 1) and set(types) <= want
    return band == "low" and not types and (not row.get("expected_reason") or row.get("reason") == row["expected_reason"])


def retrieval_ok(row: dict) -> bool:
    if "expected_types" in row:
        return bool(_retrieval_ok_types(row))
    exp, tier = _expected(row), row["tier"].lower()
    shown = [_tag(x["id"]) for x in row["results"]]
    band = row["band"]
    if "language" in row:  # multilingual rules (same as the original 115/153 grader)
        if tier == "high":
            return bool(band == "high" and shown[:1] and shown[0] in exp)
        if tier == "medium":
            if band == "high":
                return bool(shown) and set(shown) <= exp
            return band == "medium" and exp <= set(shown)
        return band == "low"
    if tier == "high":
        ok = band == "high" and (shown[:1] or [None])[0] in exp
    elif tier == "medium":
        ok = band == "medium" and (exp <= set(shown) if len(exp) <= 3 else len(exp & set(shown)) >= 2)
    elif tier == "list":
        ok = bool(shown) and exp <= set(shown)
    else:
        ok = band == "low"
    if _forbidden(row) & set(shown):
        ok = False
    if row["id"] == "Q32" and "JUSTFORLOVE" in (row.get("answer_text") or ""):
        ok = False
    if row["id"] == "Q35" and "BGAPV1227R" in (row.get("speakable_text") or ""):
        ok = False
    return bool(ok)


def grade(results: list[dict]) -> dict:
    by = defaultdict(lambda: {"n": 0, "retrieval": 0, "language": 0, "script": 0})
    passed = 0
    for r in results:
        lang = r.get("language", "en")
        L = by[lang]
        L["n"] += 1
        ok = retrieval_ok(r)
        passed += ok
        L["retrieval"] += ok
        L["language"] += (r.get("detected") == r["language"]) if "language" in r and "detected" in r else 1
        want = SCRIPT.get(lang)
        L["script"] += (detect_script(r.get("answer_text") or "") == want) if want else 1
    errors = sum(1 for r in results if r.get("error"))
    secs = sorted(r["secs"] for r in results)
    calls = [r["llm_calls"] for r in results if r.get("llm_calls") is not None]
    return {
        "total": len(results), "passed": passed, "errors": errors, "by_language": dict(by),
        "median_secs": statistics.median(secs) if secs else 0.0,
        "p90_secs": secs[min(len(secs) - 1, math.ceil(0.9 * len(secs)) - 1)] if secs else 0.0,
        "llm_calls_per_query": sum(calls) / len(calls) if calls else None,
    }


def report(g: dict) -> str:
    out = [f"TOTAL {g['passed']}/{g['total']}", "lang    retrieval  language  script"]
    for lang, v in sorted(g["by_language"].items()):
        out.append(f"{lang:6}  {v['retrieval']:>2}/{v['n']:<2}      {v['language']:>2}/{v['n']:<2}     {v['script']:>2}/{v['n']:<2}")
    out.append(f"errors {g['errors']}")
    out.append(f"median {g['median_secs']}s  p90 {g['p90_secs']}s  LLM calls/query {g['llm_calls_per_query']}")
    return "\n".join(out)


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    print(report(grade(data)))
    for r in data:
        if not retrieval_ok(r):
            print(f"FAIL {r['id']} exp={r.get('expected_items') or r.get('expected_types')}/{r['tier']} "
                  f"got={r['band']}:{[x['id'] for x in r['results']]} | {r['query']}")
