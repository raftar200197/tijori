# Regional-Language Retrieval Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make regional-language queries find the right item and answer in the user's script, with one general mechanism (vector meaning search + one small structured parse + deterministic scoring) at about one small LLM call per query.

**Architecture:** `/query` runs Atlas `$vectorSearch` on the raw query text and a small Gemini parse (types, dates with precision, names, ask, language) in parallel; a deterministic, language-independent scorer combines them; answers come from templates (native script) and use an LLM only for `status` asks or facts no single field holds. Rule-based understanding stays only as the fallback when the parse fails. Voice: Sarvam `codemix` transcription with vault names as `keyterms`, `bulbul:v4-flash` speech per language.

**Tech Stack:** Python 3.12, FastAPI, pymongo async (Atlas, Automated Embedding `voyage-4`), google-genai (`gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`), Sarvam REST (`saaras:v4`, `bulbul:v4-flash`), pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-regional-retrieval-design.md`

## Global Constraints

- API contract unchanged: request/response shapes, `band` (high/medium/low), `results[].score`, `answer_text`, `speakable_text`, `reason` ∈ {`no_items_of_type`, `no_match`, `still_processing`, `unclear_speech`}.
- Storage unchanged: collections, document shapes, the Atlas vector index definition.
- No new per-language word lists, regexes or per-case rules in the query path. `understand_rules` stays only as the parse-failure fallback; do not extend it.
- Bands: high ≥ 80 and ≥ 10 ahead; medium 50–79 or close (up to 3); low < 50.
- Approximate dates: item date inside [from − 7 days, to + 7 days]. Exact: inside [from, to].
- Sensitive values (PAN, Aadhaar, passwords, account numbers) never appear in an LLM prompt (masked as `[hidden]`), `answer_text` or `speakable_text`.
- Ship gates (production settings, `ANSWER_WITH_LLM=true`): multilingual ≥ 138/153 and > 115/153; English ≥ 15/17 with no new failures vs baseline; all 8 spec demos pass; median latency ≤ 2 s; average ≤ 1.2 LLM calls per query.
- Unit tests never call the network (Gemini, Sarvam, Atlas are mocked); evals are the integration check.

## Review Focus

- Parse returns malformed or partial JSON (unknown doc type, bad date, missing keys) → query still answers via validation + rules fallback, never a 500. (Task 2: `test_parse_validation_*`)
- Parse slower than its budget or 429/503 → rules fallback within the request; latency bounded. (Task 2: `test_understand_falls_back_on_parse_failure`)
- Brand-new user / empty vault → `low` + `no_items_of_type`, keyterms `[]`, no crash. (Task 3: `test_empty_vault_low`; Task 5: `test_keyterms_empty_vault`)
- User asks for a sensitive fact ("my PAN number") → item shown, answer says "on screen", value absent from answer and speakable. (Task 4: `test_sensitive_fact_never_in_answer`)
- Voice transcript empty or noise → `low` + `unclear_speech` without calling the parse. (Task 6: `test_unclear_skips_parse`)

---

### Task 0: Clean start

**Files:** `backend/app/ai/gemini.py`, `backend/app/config.py`, `backend/app/services/retrieval.py` (working-tree changes only)

- [ ] **Step 1: Discard the uncommitted re-ranker**

Run: `git checkout -- backend/app/ai/gemini.py backend/app/config.py backend/app/services/retrieval.py && git status --short backend/app`
Expected: no `M` lines for those three files.

- [ ] **Step 2: Baseline tests pass**

Run: `cd backend && .venv/bin/python -m pytest -q`
Expected: `52 passed`.

---

### Task 1: Evals in the repo, LLM-call counter, baseline

**Files:**
- Create: `backend/evals/__init__.py`, `backend/evals/data/sheet_17.json`, `backend/evals/data/multilingual_153.json`, `backend/evals/data/demo_8.json`, `backend/evals/seed_eval_vault.py`, `backend/evals/run.py`, `backend/evals/grade.py`, `backend/evals/README.md`
- Modify: `backend/app/ai/gemini.py` (call counter)
- Test: `backend/tests/test_evals_grade.py`

**Interfaces:**
- Produces: `gemini.CALLS: collections.Counter` (key = purpose string: `"extract" | "parse" | "answer" | "understand"`), incremented once per `_generate_json` call (not per retry); `_generate_json(parts, *, purpose: str, ...)`.
- Produces: `evals.grade.grade(results: list[dict]) -> dict` returning `{"total": int, "passed": int, "by_language": {lang: {"n", "retrieval", "language", "script"}}, "median_secs": float, "p90_secs": float, "llm_calls_per_query": float}`.
- Produces: `python -m evals.run --set sheet_17|multilingual_153|demo_8 --out PATH [--pace SECONDS] [--base URL --admin-key KEY]` (default: in-process against user `eval`, or `demo` for `demo_8`, with `ANSWER_WITH_LLM=true`, rate limits off; with `--base`: HTTP against that deployment, sending `X-Admin-Key`, `llm_calls` recorded as null). Records per query `band, results, answer_text, speakable_text, language, secs, llm_calls`.

Data files: copy from the session scratchpad grading inputs — `queries_v2_norm.json` → `sheet_17.json`, `queries_multi.json` → `multilingual_153.json`; `demo_8.json` holds the 8 spec queries with expected doc types/bands (weekend → medium {movie_ticket ×2}; Saturday → high movie_ticket PVR; PAN → high pan_card; grocery → high grocery_list; whiteboard → high whiteboard; boarding pass → high boarding_pass; WiFi → high wifi; train ticket → low `no_items_of_type`). `seed_eval_vault.py` copies the 13 production items (map in the spec's "Decisions from review"; current IDs: TJ-001 `itm_8800dc1627f8`, TJ-002 `itm_706c06de6b83`, TJ-003 `itm_044e92636ae4`, TJ-004 `itm_ea83386278ff`, TJ-005 `itm_208b4d105cb9` + `itm_b133ae3c9e25`, TJ-006 `itm_374e13a8acb0`, TJ-007 `itm_d42cec6ff52b`, TJ-008 `itm_22b22ddcd707`, TJ-009 `itm_aec6f9756419`, TJ-010 `itm_71153ed8c27f`, TJ-011 `itm_7fa6ff31dc1a`, TJ-012 `itm_f12e5e6ed79f`) to user `eval` as `eval_TJ-0xx`, re-writing chunks. Grading rules: as in the spec (high = top expected; medium = all expected shown; low = none shown; language = detected matches; script = `detect_script(answer)` matches the query's script).

- [ ] **Step 1: Write the failing grader test**

```python
def test_grade_counts_and_gates():
    rows = [
        {"id": "te-IN:Q01", "language": "te-IN", "query": "రెండు వారాల క్రితం bill", "expected_items": "TJ-001", "tier": "High",
         "band": "high", "results": [{"id": "eval_TJ-001"}], "detected": "te-IN", "answer_text": "ఇదిగో మీ bill.", "secs": 1.0, "llm_calls": 1},
        {"id": "te-IN:Q36", "language": "te-IN", "query": "RC", "expected_items": "None (TJ-004 is not an RC)", "tier": "Low",
         "band": "high", "results": [{"id": "eval_TJ-004"}], "detected": "te-IN", "answer_text": "ఇదిగో", "secs": 3.0, "llm_calls": 2},
    ]
    g = grade(rows)
    assert g["passed"] == 1 and g["total"] == 2
    assert g["by_language"]["te-IN"]["retrieval"] == 1
    assert g["median_secs"] == 2.0 and g["llm_calls_per_query"] == 1.5
```

- [ ] **Step 2: Run it** — `cd backend && .venv/bin/python -m pytest tests/test_evals_grade.py -v` → FAIL (`ModuleNotFoundError: evals`).
- [ ] **Step 3: Implement** `evals/grade.py`, data files, `seed_eval_vault.py`, `run.py`, and the `CALLS` counter + `purpose=` argument in `gemini._generate_json` (update its three callers: `extract_item` → `"extract"`, `understand_query` → `"understand"`, `compose_answer` → `"answer"`).
- [ ] **Step 4: Run** — `.venv/bin/python -m pytest -q` → all pass (53).
- [ ] **Step 5: Record the baseline** — `.venv/bin/python -m evals.seed_eval_vault && .venv/bin/python -m evals.run --set sheet_17 --out /tmp/base_17.json --pace 6 && .venv/bin/python -m evals.run --set multilingual_153 --out /tmp/base_153.json --pace 4 && .venv/bin/python -m evals.run --set demo_8 --out /tmp/base_demo.json --pace 4`, then grade each; write the three summaries (pass counts, per-language table, median/p90, LLM calls/query) into `backend/evals/README.md` under "Baseline (main, 2026-11-30)".
- [ ] **Step 6: Commit** — `git add backend/evals backend/app/ai/gemini.py backend/tests/test_evals_grade.py && git commit -m "evals: test sets, runner, grader, LLM-call counter, baseline"`

---

### Task 2: Structured query parse

**Files:**
- Modify: `backend/app/ai/gemini.py` (replace `UNDERSTAND_PROMPT`/`understand_query` with `PARSE_PROMPT`/`parse_query`)
- Modify: `backend/app/services/understanding.py` (extend `Understanding`; add `understanding_from_parse`)
- Modify: `backend/app/config.py` (`gemini_parse_timeout: float = 2.5`)
- Test: `backend/tests/test_parse.py`

**Interfaces:**
- Produces: `async def gemini.parse_query(*, text: str, now: datetime, language_hint: str | None, conversation: list[dict]) -> dict` — `purpose="parse"`, minimal thinking, timeout `gemini_parse_timeout`; returns the spec's JSON (`language, script, ask, types, not_types, date{from,to,precision,refers_to}, names, fact_wanted, unclear`).
- Produces: `Understanding` gains fields `not_types: list[str]`, `date_precision: str = "exact"`, `date_refers: str = "either"`, `names: list[str]`, `ask: str = "show"`, `fact_wanted: str | None = None`, `parsed: bool = False`. Existing fields keep their meaning (`doc_types` = parse `types`, `entities` = `names`, `search_text` = raw query).
- Produces: `def understanding_from_parse(text: str, parse: dict, language_hint: str | None, script: str) -> Understanding | None` — pure; normalizes types with `doctypes.normalize` and drops unknowns/`other`; parses ISO dates (invalid → no date); clamps `precision ∈ {exact, approximate}`, `refers_to ∈ {event, saved, either}`, `ask ∈ {show, fact, list, status}`; returns `None` if `types`/`names`/`date`/`ask` are all unusable.
- Produces: `async def retrieval.understand(text, language_hint, conversation=()) -> Understanding` — parse first; on `GeminiUnavailable` or `None` → `understand_rules` (unchanged).

`PARSE_PROMPT` content: the spec's §② rules — target/cues/constraints split; cues soft (approximate dates; "last week"/"recently"/"couple of weeks" are approximate; "saw it on LinkedIn" is a cue); named brands/people/places and different-kind document types are hard (`not_types`); filler is not a name; word traps ("Mom" ≠ "The Mom Test"); `refers_to: saved` when the user describes when they got/saved/were sent it; today's date and the session's last 2 turns supplied; the fixed type list supplied.

- [ ] **Step 1: Write failing tests**

```python
NOW = datetime(2026, 11, 30, 10, tzinfo=ZoneInfo("Asia/Kolkata"))

def test_parse_maps_to_understanding():
    p = {"language": "te-IN", "script": "Telu", "ask": "show", "types": ["invoice", "Bill"], "not_types": [],
         "date": {"from": "2026-11-09", "to": "2026-11-23", "precision": "approximate", "refers_to": "event"},
         "names": ["plumber"], "fact_wanted": None, "unclear": False}
    u = understanding_from_parse("రెండు వారాల క్రితం plumber bill", p, None, "Telu")
    assert u.doc_types == ["invoice", "bill"] and u.date_precision == "approximate" and u.date_refers == "event"
    assert u.date_from == date(2026, 11, 9) and u.names == ["plumber"] and u.parsed and u.language == "te-IN"

def test_parse_validation_drops_bad_values():
    p = {"types": ["spaceship", "other"], "date": {"from": "yesterday", "precision": "fuzzy"}, "ask": "dance", "names": []}
    assert understanding_from_parse("x", p, None, "Latn") is None

def test_parse_validation_keeps_partial():
    u = understanding_from_parse("RC", {"types": ["vehicle_rc"], "not_types": ["insurance"], "ask": "show"}, None, "Latn")
    assert u.doc_types == ["vehicle_rc"] and u.not_types == ["insurance"] and u.date_from is None

def test_voice_language_hint_wins():
    u = understanding_from_parse("q", {"language": "hi-IN", "types": ["offer"], "ask": "fact"}, "te-IN", "Latn")
    assert u.language == "te-IN"

async def test_understand_falls_back_on_parse_failure(monkeypatch):
    async def boom(**k): raise gemini.GeminiUnavailable("429")
    monkeypatch.setattr(gemini, "parse_query", boom)
    monkeypatch.setattr(gemini, "available", lambda: True)
    u = await retrieval.understand("Kal ki flight ka boarding pass", "hi-IN")
    assert not u.parsed and u.doc_types[0] == "boarding_pass"
```

(Run async tests with `asyncio.run` inside a sync test — the project has no pytest-asyncio.)

- [ ] **Step 2: Run** — `.venv/bin/python -m pytest tests/test_parse.py -v` → FAIL.
- [ ] **Step 3: Implement** the interfaces above.
- [ ] **Step 4: Run** — `.venv/bin/python -m pytest -q` → all pass.
- [ ] **Step 5: Commit** — `git commit -am "query understanding: structured Gemini parse, rules only as fallback"` (add the new test file).

---

### Task 3: Deterministic structural scoring

**Files:**
- Modify: `backend/app/services/doctypes.py` (type relations)
- Modify: `backend/app/services/scoring.py` (`type_component`, `date_component`, names, keyword component, exclusions)
- Modify: `backend/app/services/retrieval.py` (`vector_scores` called with the raw query text)
- Test: `backend/tests/test_scoring_structure.py`

**Interfaces:**
- Produces: `doctypes.RELATED: dict[str, set[str]]` (symmetric groups, e.g. {invoice, bill, receipt}, {boarding_pass, flight_ticket}, {resume, website}, {note, whiteboard, meeting_notes}, {offer}); `doctypes.NEUTRAL = {"other", "note", "link"}`; `def doctypes.type_fit(item_type: str | None, asked: list[str], excluded: list[str]) -> float | None` → `None` = excluded, `1.0` asked, `0.6` related, `0.5` neutral, `0.0` different kind.
- Produces: `scoring.date_component(item, u, tz) -> float | None` — `None` when the item has no date relevant to `u.date_refers` (neutral: drop the date weight for that item); window per Global Constraints; `1.0` inside, `0.0` outside.
- Produces: `scoring.score_items(items, u, vec_scores, tz) -> list[Scored]` (signature unchanged): excluded items omitted; a clear date miss caps at 45; names: each `u.names` token found in the item +5 (max +10), none found −30 unless the date fits; a name match overrides a guessed type (type fit ≥ 0.85) but never `not_types`; keyword component: query tokens containing a digit or ≥ 6 uppercase alphanumerics (IDs, codes, PNRs) matched exactly in the item add up to +15.
- Consumes: `Understanding` fields from Task 2.

Remove from the query path: entity/filler heuristics that only exist for rules (`name_ents` regex filter) when `u.parsed` is true; keep them for the fallback path.

- [ ] **Step 1: Write failing tests** — helper `inv(item_id, doc_type, event=None, saved=None, text="")` in the test file builds an item dict (`id`, `doc_type`, `title=text`, `summary=text`, `event_date`/`created_at` as IST datetimes, `fields=[]`, `tags=[]`); vector scores passed explicitly:

```python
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
```

- [ ] **Step 2: Run** — `.venv/bin/python -m pytest tests/test_scoring_structure.py -v` → FAIL.
- [ ] **Step 3: Implement** the interfaces above; change `run_query` to call `vector_scores(db, user_id, text)` (raw query).
- [ ] **Step 4: Run** — `.venv/bin/python -m pytest -q` → all pass, including `tests/test_acceptance.py` (rules path).
- [ ] **Step 5: Commit** — `git commit -am "scoring: type relations, date precision and saved-date, names, ID keywords"` (add test file).

---

### Task 4: Answers in the user's script, LLM only when needed

**Files:**
- Modify: `backend/app/services/answers.py`
- Modify: `backend/app/ai/gemini.py` (`compose_answer` takes `script`; prompt states native script unless the user wrote romanized)
- Test: `backend/tests/test_answers_script.py`

**Interfaces:**
- Produces: `answers.tmpl(key: str, lk: str, script: str = "Latn") -> str` — Hindi with `script == "Deva"` uses new Devanagari templates (all keys in `T`); other languages unchanged.
- Produces: `answers.template_answer(band, language, results, reason, asked_type, tz, query=None, script="Latn", fact_wanted=None) -> str` — when `fact_wanted` names a non-sensitive field of the top item → "<Label>: <value>."; sensitive → the `high_sensitive` template.
- Produces: `def answers.needs_llm_answer(u: Understanding, band: str, top: dict | None) -> bool` — `True` iff `u.ask == "status"`, or `u.ask == "fact"` and `fact_wanted` is not a field of `top`; else `False`.

- [ ] **Step 1: Write failing tests**

```python
def test_devanagari_hindi_template():
    out = template_answer("high", "hi-IN", [{"doc_type": "invoice", "title": "Ram", "fields": []}], None, "invoice", TZ, script="Deva")
    assert detect_script(out) == "Deva"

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
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement.** **Step 4: Run** `.venv/bin/python -m pytest -q` → all pass (incl. `test_templates_cover_ten_languages`).
- [ ] **Step 5: Commit** — `git commit -am "answers: native-script templates, fact_wanted, LLM answer only for status/unmapped facts"`.

---

### Task 5: Voice — codemix, vault keyterms, language hint, v4 speech

**Files:**
- Create: `backend/app/services/vocab.py`
- Modify: `backend/app/ai/sarvam.py`, `backend/app/routers/voice.py`, `backend/app/config.py`, `backend/.env.example`
- Test: `backend/tests/test_voice.py`

**Interfaces:**
- Produces: `def vocab.keyterms_from_items(items: list[dict], limit: int = 50) -> list[str]` — distinct values (≤ 64 chars) of non-sensitive fields with keys in {`company`, `brand`, `store`, `theatre`, `movie`, `person`, `insurer`, `airline`, `network`, `platform`, `shared_by`, `route`} plus title words that start uppercase and aren't the first word; most recent items first; at most `limit`.
- Produces: `async def vocab.vault_keyterms(db, user_id: str) -> list[str]` (loads ≤ 200 recent ready items, projection of `fields`/`title`).
- Produces: `sarvam.transcribe(audio, filename, content_type, language_hint, keyterms: list[str] | None = None) -> dict` — form fields `model`, `mode` (config default `codemix`), `language_code`, and `keyterms` (JSON array, omitted when empty).
- Produces: `sarvam.speak(text, language) -> bytes` — model `sarvam_tts_model` (default `bulbul:v4-flash`), speaker from `sarvam_tts_speakers: dict[str, str]` (per language code); on HTTP 400 retry once with `bulbul:v3` / `shubh`.
- Router: `/voice/transcribe` passes `await vault_keyterms(db, user)` and, when `language_hint` is absent, the user's `settings.preferred_language`.

Speaker IDs: before writing the map, call `/text-to-speech` with model `bulbul:v4-flash` and speaker `invalid`; the 400 response lists valid speakers. Pick one per language code from that list and put the map in config.

- [ ] **Step 1: Write failing tests** (monkeypatch `httpx.AsyncClient.post` to capture the request and return a fake response):

```python
def test_keyterms_from_items():
    items = [{"title": "Discount offer from The Whole Truth", "fields": [{"key": "brand", "value": "The Whole Truth"},
              {"key": "pan", "value": "ABCPS1234K", "sensitive": True}]},
             {"title": "ENE Repeat movie ticket", "fields": [{"key": "theatre", "value": "PVR: Nexus, Koramangala"}]}]
    terms = keyterms_from_items(items)
    assert "The Whole Truth" in terms and "PVR: Nexus, Koramangala" in terms and "ABCPS1234K" not in terms

def test_keyterms_empty_vault():
    assert keyterms_from_items([]) == []

def test_transcribe_sends_codemix_and_keyterms(monkeypatch): ...   # asserts data["mode"] == "codemix" and json.loads(data["keyterms"]) == ["DoorDash"]
def test_speak_falls_back_on_400(monkeypatch): ...                # first call 400 → second call uses bulbul:v3 / shubh
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement**; update `.env.example` (`SARVAM_STT_MODE=codemix`, `SARVAM_TTS_MODEL=bulbul:v4-flash`) and push the two values to Vercel production. **Step 4: Run** — all pass.
- [ ] **Step 5: Commit** — `git commit -am "voice: codemix STT with vault keyterms and language hint, bulbul v4 per-language speakers"` (add new files).

---

### Task 6: Wire the query path

**Files:**
- Modify: `backend/app/services/retrieval.py` (`run_query`, `understand`, `make_answer`)
- Test: `backend/tests/test_query_flow.py`

**Interfaces:**
- Consumes: Tasks 2–5.
- Behaviour of `run_query` (signature and return dict unchanged): if `text.strip()` is empty → low/`unclear_speech`, no parse call. Else run `understand(text, language, conversation=last 2 turns of the session)` and `vector_scores(db, user_id, text)` concurrently (`asyncio.gather`); language = `language` hint if given, else the parse's; script = `detect_script(text)`. Score, band, PAN-field fallback (existing), then answer: `template_answer(..., script=, fact_wanted=)` unless `needs_llm_answer(...)` → `compose_answer(..., script=)`. Remove the Sarvam `identify_language` call from the query path.
- `list` asks (contract has no list band): every scored item ≥ 50, capped at 3 → `medium` (`high` if exactly one). `status` asks score like `show`; only the answer differs.
- Extract a pure helper used by `run_query` so it is testable without Mongo: `def rank(items: list[dict], u: Understanding, vec: dict[str, float], tz) -> tuple[str, list[Scored]]` (applies `score_items`, the list rule, then `pick_band`).

- [ ] **Step 1: Write failing tests**

```python
def test_unclear_skips_parse(monkeypatch):
    called = []
    monkeypatch.setattr(gemini, "parse_query", lambda **k: called.append(1))
    out = asyncio.run(retrieval.understand("   ", None))
    assert out.unclear and not called

def test_rank_contract_bands():  # seed_views from tests/test_acceptance.py
    u = Understanding(text="weekend movie", parsed=True, doc_types=["movie_ticket"], ask="show",
                      date_from=date(2026, 12, 5), date_to=date(2026, 12, 6), date_precision="exact", date_refers="event")
    band, shown = rank(seed_views(), u, {}, TZ)
    assert band == "medium" and len(shown) == 2

def test_rank_list_ask_caps_at_three():
    u = Understanding(text="all my tickets", parsed=True, doc_types=["movie_ticket", "flight_ticket", "boarding_pass"], ask="list")
    band, shown = rank(seed_views(), u, {}, TZ)
    assert band == "medium" and 1 < len(shown) <= 3
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement.** **Step 4: Run** — `.venv/bin/python -m pytest -q` → all pass.
- [ ] **Step 5: Commit** — `git commit -am "query path: parse + vectors in parallel, deterministic rank, LLM answer only when needed"`.

---

### Task 7: Measure against the gates, listen, ship

**Files:**
- Modify: `backend/evals/README.md`, `backend/README.md` (query pipeline section), `docs/superpowers/specs/2026-11-30-regional-retrieval-design.md` (status line)

- [ ] **Step 1: Run the three sets on the new code** — same commands as Task 1 Step 5 with `--out /tmp/new_*.json`; grade each.
- [ ] **Step 2: Check every gate** from Global Constraints; list any English query that passed in the baseline and fails now. If a gate fails, stop and report the numbers instead of tuning per case (tuning is allowed only on `doctypes.RELATED`, weights, windows, and `PARSE_PROMPT` rules — never new per-query rules).
- [ ] **Step 3: Listen test** — for each of the 10 languages, `POST /api/voice/speak` with one native-script answer from the run; confirm audio plays and pronunciation is understandable; note any language that needs a different speaker.
- [ ] **Step 4: Document** — record new vs baseline numbers in `backend/evals/README.md`; update `backend/README.md` "How a query works"; set the spec status to `implemented`.
- [ ] **Step 5: Ship** — `git push origin main`; wait for the "Deploy Backend" Action to succeed; run `demo_8` against production (`--base https://tijori-backend.vercel.app` with the admin key) and confirm all 8 pass.
