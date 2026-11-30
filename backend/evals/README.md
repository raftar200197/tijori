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
