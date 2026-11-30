# Regional-language retrieval: meaning search + structured parse

Date: 2026-11-30 · Status: proposed

## Why

Tijori is voice-first for Indian users. Queries arrive in 10+ languages, in native script or romanized, code-mixed
with English nouns ("రెండు వారాల క్రితం plumber repair చేసిన bill చూపించు"). Today regional queries pass 115/153
(75%) on our multilingual test set versus 15/17 in English.

The cause is structural: query understanding is hand-written rules (keyword lists per language, regex for "kal",
"last wk", "couple of wks back", rule ordering, filler-word lists). Every new phrasing or language needs a patch, and
patches break other cases (the "code → offer" rule broke "QR code"). The owner wants a **general** solution, not more
patches, at **low money per query**.

## Goals

1. Regional queries return the correct item(s) and answer in the user's language and script.
2. One mechanism for every language and phrasing: no per-language word lists or per-case rules in the query path.
3. Low cost per query: about one small LLM call on average (today: two; the measured re-ranker: two to three).
4. Same or better English accuracy; the 8 spec demo queries keep passing.

## Non-goals

- No change to the API contract (request/response shapes, `band`, `results[].score`, `answer_text`,
  `speakable_text`, `reason` codes).
- No change to how data is stored (collections, documents, the Atlas vector index). Search-chunk *text* may get
  richer only in the optional phase 2 below.
- No per-user auth, no frontend changes, no extraction-prompt changes in phase 1.
- Document reading (OCR / extraction) improvements are a **separate follow-up project**: stronger model for reading
  only, send short PDFs as PDFs (keep table layout), chunk long documents' full text, move per-type key lists into a
  data table. Measured against the owner's seed sheet.

## Anti-goals (failure even if it "works")

- Accuracy bought with new hand-written special cases.
- A design where search stops working when Gemini is slow or out of quota.
- Hard constraints broken for recall: an insurance policy shown as an RC, a shower invoice as a geyser bill.
- Sensitive values (PAN, Aadhaar, passwords) reaching an LLM prompt beyond today's masking, or being spoken.

## Constraints and facts

- Atlas Automated Embedding (voyage-4, multilingual) is live; billing was added on 2026-11-30 and the query limit is
  now high (12 consecutive vector searches succeeded). Each chunk is already embedded; we send query text, Atlas
  embeds it.
- Pure vector search on 12 regional queries: 9/12 top-1 correct; it fails on dates ("two weeks ago", "last week").
- Gemini free/paid tier has 503/429 spikes; the client already retries on a fallback model
  (`gemini-3.1-flash-lite`).
- Vault size today: ~35 items; design for ≤500 items per user (current scan limit).
- Test sets: 17 English queries (sheet), 153 = 17 × 9 languages, 8 spec demo queries.

## Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| A | **Meaning search (vectors) + one small structured parse + deterministic scoring** | One cheap call per query; general by construction; deterministic ranking | **Chosen** |
| B | Translate every query to English (Sarvam Translate), then the English pipeline | Pays per query for translation; mangles names/romanization; still depends on English rules | Rejected |
| C | LLM re-ranker over top candidates (prompt supplied by the team) | Measured: +3 points (115→120/153), 2× latency (median 3.2 s, p90 7.1 s), broke RC/geyser constraints, answer script worse (145→137) | Rejected; its reasoning rules are reused in the parse prompt |

## Design (Approach A)

```
query ──► ① MEANING  Atlas $vectorSearch on raw query text (any script) ─► similarity per item  ┐ in
      └─► ② PARSE    small model → JSON (types, dates, names, ask, language) ─────────────────┘ parallel
                     ③ SCORE   deterministic, language-independent ─► band + results (contract unchanged)
                     ④ ANSWER  template by default; LLM wording only when needed
```

### ① Meaning

- Query the existing vector index with the **raw query text** (not a translation), top 20 chunks, best score per
  item. Always on (no 60 s keyword backoff unless Atlas actually errors).
- Keep a small keyword component for exact tokens vectors handle poorly: IDs, codes, PNRs, booking IDs.

### ② Parse (replaces rule-based understanding)

One call to the cheapest Gemini model (`gemini-3.5-flash-lite`, minimal thinking, fallback model on 503/429), input:
the query, today's date/time (IST), the fixed document-type list, and the last 2 turns of the session (for
follow-ups like "Saturday wala"). Output JSON only:

```json
{"language": "te-IN", "script": "Telu",
 "ask": "show | fact | list | status",
 "types": ["invoice", "bill"], "not_types": ["train_ticket"],
 "date": {"from": "2026-11-09", "to": "2026-11-23", "precision": "exact | approximate", "refers_to": "event | saved | either"},
 "names": ["plumber"], "fact_wanted": "policy_number | null",
 "unclear": false}
```

Prompt rules are adapted from the team's re-ranker prompt: split target / cues / constraints; cues are soft
(approximate dates, "saw it on LinkedIn"); named brands/people and different-kind document types are hard; conversational
filler is not a name; word traps ("Mom" ≠ "The Mom Test").

- Language: voice queries keep the speech-to-text language; otherwise the parse's `language`/`script`. Unicode script
  detection stays as a free sanity check. Sarvam text language ID is no longer called on the query path.
- If the parse fails or times out (≈2 s budget), fall back to today's rule-based understanding. Rules stay only as
  this fallback; no new rules are added.

### ③ Score (deterministic)

For every ready item of the user (≤500), 0–100 from:

- **meaning**: vector similarity from ① (plus the keyword component for IDs/codes);
- **type fit**: asked type = full credit; a related type = partial (a single static relation table over the existing
  type list, e.g. bill ≈ invoice ≈ receipt; boarding pass ≈ flight ticket); `not_types` or a different kind = excluded;
- **date fit**: `exact` → item date inside [from, to]; `approximate` → inside [from − 7 d, to + 7 d]; check the item's
  event date and/or saved date per `refers_to`; a clear miss caps the score below the medium threshold; an item with
  no relevant date is neutral;
- **names**: a named brand/person/place present in the item raises it; absent lowers it (hard when the parse marks it
  as the defining detail);
- existing rules kept: boarding pass supersedes its ticket; PAN-style fact lookup in another document when the asked
  type has no items.

Bands unchanged: high ≥ 80 and ≥ 10 ahead; medium 50–79 or close (up to 3); low < 50 with `reason`.

### ④ Answer

- `show` with a confident match → template in the user's language (10 languages exist; Devanagari users get
  Devanagari Hindi, fixing today's romanized replies).
- `fact` where `fact_wanted` maps to a field → template filled from that field (sensitive fields: "on screen").
- One small LLM answer call only for: medium choices that need natural naming, `status` asks (expired/closed vs
  today), or facts not stored as a single field. Sensitive values stay masked as today.

### Voice (Sarvam) — owner decisions

- **Answer script (owner decided):** answers are shown and spoken in the user's **native script** (Telugu in Telugu
  script, Hindi in Devanagari…), for voice and for typed native-script queries. Typed romanized queries still get a
  romanized reply in the same style.
- **Speech-to-text mode (owner decided):** `codemix` instead of `translit` — Indian-language words come back in their
  own script, English words in Latin. Vectors and the parse handle both.
- **Keyterms:** pass up to 50 names from the user's vault (brands, people, places, titles: `names`/`company`/`theatre`/
  `movie`/`brand` fields, item titles' proper nouns) as `keyterms` to `saaras:v4`, so names are recognised at the source
  ("dor dash jab" → "DoorDash job"). Built from the vault per request (cheap query), no extra Sarvam call.
- **Language hint:** pass the user's `preferred_language` setting to speech-to-text when set; otherwise auto-detect.
- **Text-to-speech:** move to `bulbul:v4-flash` with a speaker per language (fallback `bulbul:v3`/`shubh`). Speak the
  native-script answer. Verify by listening to one answer per language before shipping.

### Measuring

- Add the three test sets and the runner to the repo (`backend/evals/`), runnable against a seeded eval vault.
- Report per language: retrieval, language, answer script; plus median/p90 latency and LLM calls per query.
- Ship only if: multilingual ≥ 90% (target; must beat 115/153), English ≥ 15/17 with no new failures, all 8 spec
  demos pass, median latency ≤ 2 s, average ≤ 1.2 LLM calls per query.

## Phase 2 (optional, needs owner approval): save-time enrichment

At processing time (once per item, not per query), add to the search-chunk text: the item's purpose and category
inferred from content (e.g. "plumbing repair"), and the document type named in the main Indian languages. Improves
both vector and keyword recall in all languages. Collections and fields stay the same; chunk text gets richer;
existing items need a one-off re-index.

## Decisions from review (marked: author's call)

- **Test sets and gold labels** (author's call): commit to `backend/evals/` — the owner's sheet (17 queries with
  `expected_items` / `expected_confidence`; Q12 corrected to TJ-010), the owner's 153 = 17 × 9 translations (same
  expectations per query), and the 8 spec demo queries. Measured against the same eval vault as the 115/153 baseline:
  user `eval` in Atlas, holding copies of the 13 production items for sheet rows TJ-001…TJ-012 (TJ-005 is two
  screenshots). Pass rules are today's grader: high = top item expected; medium = all expected shown; low = nothing
  shown; language = detected code matches; answer script = reply's Unicode script matches the query's.
- **Names vs types** (author's call): a name the user says overrides a *guessed* type (`types`), never an explicit
  `not_types`. "Different kind" = not the asked type and not in its relation row. Items typed `other`, `note` or
  `link` are neutral on type.
- **Re-ranker code** (author's call): discard the uncommitted re-ranker; start from `main`. Reuse its session-history
  lookup for the parse's conversation input.
- **`list` / `status`** (author's call): contract unchanged. `list` → every item passing the cut, capped at 3, band
  medium (high if exactly one). `status` changes only answer wording (it triggers the LLM answer call), not scoring.
- **Settings for the gates** (author's call): production settings (`ANSWER_WITH_LLM=true`). Re-run the baseline under
  the same settings before comparing.

## Left to the builder

- Exact weights and the type-relation table (tune on the test sets, not per case).
- Prompt wording within the rules above; timeouts within the latency goal.
- How the eval vault is seeded and where the runner reads its keys.
