# Evals

Repeatable retrieval evals for Tijori. Three test sets in `data/`:

- `sheet_17.json` - the owner's 17-query sheet (English/Hinglish), gold labels `expected_items` / `tier`.
- `multilingual_153.json` - the same 17 queries in 9 Indian languages (153).
- `demo_8.json` - the 8 spec demo queries, run against user `demo` (expects doc types/bands, not item ids).

Pass rules: high = top shown item is expected; medium = all expected shown; low = nothing shown;
language = detected code matches the query's; script = the reply's Unicode script matches the query's.

## Run

From `backend/` (needs `.env` with real keys; calls Gemini, Sarvam and Atlas):

    .venv/bin/python -m evals.seed_eval_vault          # recreate user `eval` from the production items (idempotent)
    .venv/bin/python -m evals.run --set sheet_17 --out /tmp/r17.json --pace 6
    .venv/bin/python -m evals.run --set multilingual_153 --out /tmp/r153.json --pace 4
    .venv/bin/python -m evals.run --set demo_8 --out /tmp/rdemo.json --pace 4
    .venv/bin/python -m evals.grade /tmp/r153.json     # table + failing queries

In-process by default (`ANSWER_WITH_LLM=true`, rate limits off). `--base URL --admin-key KEY` runs over HTTP
against a deployment (`llm_calls` is then null). Keep result JSONs out of git. `app.ai.gemini.CALLS` counts
Gemini calls by purpose; the runner records the per-query delta as `llm_calls`.

## Baseline (main, 2026-11-30)

Before the regional-retrieval rewrite; `ANSWER_WITH_LLM=true`, gemini-3.1-flash-lite.

### sheet_17: 15/17 pass
Fails: Q38 (UC bill of last wk: nothing found), Q42 (QR code for my ticket: shows TJ-011/012, expected TJ-009/010).
Median 2.7 s, p90 5.0 s, 1.0 LLM calls/query.

### demo_8: 8/8 pass
Median 2.0 s, p90 4.9 s, 1.0 LLM calls/query.

### multilingual_153: 106/153 pass

| language | retrieval | language ID | answer script |
|---|---|---|---|
| bn-IN | 11/17 | 17/17 | 12/17 |
| gu-IN | 11/17 | 17/17 | 11/17 |
| hi-IN | 11/17 | 17/17 | 10/17 |
| kn-IN | 14/17 | 17/17 | 16/17 |
| ml-IN | 12/17 | 17/17 | 11/17 |
| mr-IN | 10/17 | 17/17 | 12/17 |
| pa-IN | 10/17 | 17/17 | 12/17 |
| ta-IN | 13/17 | 17/17 | 16/17 |
| te-IN | 14/17 | 17/17 | 14/17 |
| total | 106/153 | 153/153 | 114/153 |

Median 1.4 s, p90 5.4 s, 2.0 LLM calls/query.

Note: an earlier prototype run of the same set scored 115/153 (script 145/153). The current grader reproduces
115 on that old output, so the drop to 106 comes from the system, most likely because today's baseline runs with LLM-composed answers
(`ANSWER_WITH_LLM=true`), which changes some bands and often answers in the wrong script (Latin transliteration).
Compare future runs against these numbers.

## Regional-retrieval path (branch feat/regional-retrieval, 2026-11-30)

Structured Gemini parse + Atlas vector search in parallel, deterministic scoring, template answers (LLM answer
only for status questions and facts no field holds). `ANSWER_WITH_LLM=true`, gemini-3.5-flash-lite (fallback
gemini-3.1-flash-lite). Gates NOT all met; spec status stays `proposed`.

| set | baseline | new | gate |
|---|---|---|---|
| sheet_17 | 15/17 (fails Q38, Q42) | 16/17 (fails Q05) | >= 15/17, no new failures: **not met** (Q05 is new) |
| demo_8 | 8/8 | 8/8 | 8/8: met |
| multilingual_153 | 106/153 | 117/153 | >= 138/153: **not met** |
| median latency | 2.7 s / 2.0 s / 1.4 s | 1.3 s / 1.4 s / 1.1 s | <= 2 s: met |
| LLM calls/query | 1.0 / 1.0 / 2.0 | 1.12 / 1.13 / 1.21 | <= 1.2: met except 153 (1.21) |

sheet_17 is the final code (3ccf164); demo_8 and multilingual_153 ran on a7868d5, which still had a prompt rule
(reverted in 3ccf164) that cost Q09 in all 9 languages. Projected without it: about 126/153 (not re-run).

### multilingual_153 by language (a7868d5)

| language | retrieval | language ID | answer script |
|---|---|---|---|
| bn-IN | 14/17 | 17/17 | 14/17 |
| gu-IN | 12/17 | 17/17 | 14/17 |
| hi-IN | 12/17 | 17/17 | 14/17 |
| kn-IN | 13/17 | 17/17 | 14/17 |
| ml-IN | 13/17 | 17/17 | 14/17 |
| mr-IN | 13/17 | 17/17 | 14/17 |
| pa-IN | 13/17 | 17/17 | 14/17 |
| ta-IN | 13/17 | 17/17 | 14/17 |
| te-IN | 14/17 | 17/17 | 14/17 |
| total | 117/153 | 153/153 | 126/153 |

Remaining failures: Q05 (9/9 + English; two LinkedIn job posts both fit "list of all LinkedIn job posts", gold
expects one), Q09 (9/9, reverted rule), Q10 (8/9; native-script "mother" parsed as a person name that the English
"Mom Test" note doesn't contain), Q01 (6/9; "two weeks ago" ranges that end before the 24 Nov invoice), Q38 (3/9,
77-79: one point short of high). Script misses are all template fact answers with an English field label
("Challan No: 02145.") for Q03, Q07, Q15.
