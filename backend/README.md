# Tijori backend

FastAPI service for Tijori: save anything, find it by asking. Design doc:
[Tijori Backend Design](https://claude.ai/artifact/ExmyGpqD5tCSqXMArfgwdL).

| Piece | Service | Code |
|---|---|---|
| API + background worker (one process) | FastAPI | `app/main.py`, `app/services/worker.py` |
| Data, vector search, auto-embeddings | MongoDB Atlas M0 + Automated Embedding (`voyage-4`) | `app/db.py` |
| Files | Cloudflare R2 (local disk fallback) | `app/storage.py` |
| Reading images/PDFs, fallback query understanding | Gemini | `app/ai/gemini.py` |
| Speech-to-text / text-to-speech | Sarvam AI | `app/ai/sarvam.py` |

## Run locally

```bash
cd backend
uv venv --python 3.12 .venv            # or: python3.12 -m venv .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
cp .env.example .env                   # then fill in the keys (instructions inside the file)
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Then:

```bash
export ADMIN_KEY=$(grep ^ADMIN_KEY= .env | cut -d= -f2-)  # /api/dev/* needs it once set
curl localhost:8000/api/dev/status -H "X-Admin-Key: $ADMIN_KEY"   # which integrations work
curl -XPOST localhost:8000/api/dev/seed -H "X-Admin-Key: $ADMIN_KEY" \
     -H 'content-type: application/json' -d '{}'   # load demo data
curl -XPOST localhost:8000/api/query -H 'content-type: application/json' \
     -d '{"text":"Kal ki flight ka boarding pass"}'
```

Interactive API docs: http://localhost:8000/docs

Only `MONGODB_URI` is required. Without R2 files go to `./data/files`; without Gemini, query
understanding uses built-in rules and new image/PDF uploads can't be read (seeded data still works);
without Sarvam the `/voice` endpoints return 503.

## Tests

```bash
.venv/bin/python -m pytest -q
```

`tests/test_acceptance.py` runs the 8 demo queries from the spec against the seed data, offline.

## How a query works

1. **Understand** (`services/understanding.py`): fast rules detect language, document type
   (movie ticket, PAN, boarding pass…) and dates ("kal", "Saturday", "weekend"). Gemini is called only
   when the rules find nothing (`GEMINI_QUERY_UNDERSTANDING=auto`).
2. **Search** (`services/retrieval.py`): Atlas `$vectorSearch` on `item_chunks` (Atlas embeds the query
   text itself), merged with keyword matching. If vector search is unavailable or rate-limited, keyword
   matching carries on alone for a minute.
3. **Score** (`services/scoring.py`): 0–100 from semantic match, type match and date match; a boarding
   pass outranks its own flight ticket for boarding-pass queries.
4. **Band**: high (≥80 and 10+ ahead), medium (50–79 or close race → up to 3 choices), low (<50 →
   reason: `no_items_of_type`, `no_match`, `still_processing`, `unclear_speech`).
5. **Answer** (`services/answers.py`): ≤15 words in the query's language (English, Hinglish, Kannada,
   Telugu). `speakable_text` never contains sensitive values (PAN, Aadhaar, passwords).

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/items/upload-url` | Presigned PUT URL (≤5 MB) |
| POST | `/api/items` | Create item from `file_key`, `text` or `url` (+ `context_text`) |
| POST | `/api/items/upload` | One-shot multipart upload (`file`, `source`, `context_text`) |
| GET | `/api/items?cursor=&limit=` | List, newest first |
| GET | `/api/items/{id}` | One item (poll while `status` is `processing`) |
| GET | `/api/items/{id}/file`, `/thumbnail` | Original file / thumbnail |
| DELETE | `/api/items/{id}` | Delete item, file and chunks |
| POST | `/api/voice/transcribe` | Multipart `audio` (+ `language_hint`) → transcript + language |
| POST | `/api/voice/speak` | `{text, language}` → MP3 |
| POST | `/api/query` | `{text, session_id?, language?, input_mode}` → band, results, answer |
| POST | `/api/query/{id}/next` | "Not this" → next best match |
| POST | `/api/query/{id}/feedback` | `{item_id, action}` |
| GET/POST | `/api/sessions`, GET `/api/sessions/{id}` | History |
| GET/PATCH | `/api/settings` | Voice on/off, confidence label, language |
| POST | `/api/dev/seed` | Demo data (`{"reset": true, "process_with_ai": false}`) |
| GET | `/api/dev/status` | Integration health |

## Protection (until per-user sign-in)

There is no sign-in yet: every request acts as `DEMO_USER_ID`. Two interim guards (`app/security.py`):

- **Admin key.** `/api/dev/*` (seed, run-jobs, status) requires `X-Admin-Key: <ADMIN_KEY>`. Without
  `ADMIN_KEY` these endpoints work locally but are refused on Vercel. Never put the key in the app.
- **Per-IP rate limits**, counted in MongoDB (`rate_limits`, auto-expiring) so they hold across Vercel
  instances. Over the limit → `429 {"detail": {"error": "rate_limited", "retry_after": s}}` + `Retry-After`.

| Bucket | Endpoints | Per minute | Per day |
|---|---|---|---|
| voice | `/voice/transcribe`, `/voice/speak` | 30 | 300 |
| upload | `/items/upload-url`, `POST /items`, `/items/upload` | 20 | 200 |
| query | `/query`, `/query/{id}/next` | 60 | 1,500 |
| write | delete, feedback, settings, new session | 60 | 1,000 |
| read | lists, item, file, thumbnail, sessions, settings | 240 | 10,000 |

Requests with a valid admin key skip the limits. Anyone can still read or delete the demo vault through
the normal endpoints; per-user sign-in is what fixes that.

## Deploy to Vercel

Secrets never go in git: `backend/.env` is gitignored, `backend/.vercelignore` keeps it out of
`vercel deploy` uploads, and the deployed app reads its keys from Vercel's Environment Variables.

**One-time setup**

```bash
npm install --global vercel
vercel login
cd backend
vercel link                        # create/link project "tijori-backend"; framework: Other
./scripts/vercel-env-push.sh       # copies every filled key from .env → Vercel (production + preview)
```

Then set the two URL variables (Vercel dashboard → tijori-backend → Settings → Environment Variables,
or `vercel env add NAME production`):

| Variable | Value |
|---|---|
| `PUBLIC_BASE_URL` | your backend URL, e.g. `https://tijori-backend.vercel.app` |
| `CORS_ORIGINS` | your frontend URL(s), comma-separated |

R2 is required on Vercel (its filesystem is read-only). In Atlas → Network Access, allow
`0.0.0.0/0`: Vercel has no fixed outbound IPs.

**Deploy**

```bash
vercel --prod                      # from backend/, or push to main (GitHub Action)
curl https://<your-backend>.vercel.app/api/dev/status -H "X-Admin-Key: $ADMIN_KEY"
curl -XPOST https://<your-backend>.vercel.app/api/dev/seed -H "X-Admin-Key: $ADMIN_KEY" \
     -H 'content-type: application/json' -d '{}'
```

For GitHub Actions deploys, add the repo secrets `VERCEL_TOKEN`, `VERCEL_ORG_ID` and
`VERCEL_BACKEND_PROJECT_ID` (see the root README). The workflow pulls env vars from Vercel at build
time; they are never stored in the repo.

**How it differs from local:** on Vercel the background worker loop can't run, so the app processes
an upload right after saving it, and again on the next `GET /api/items/{id}` status poll (the app
polls while `status` is `processing`). `POST /api/dev/run-jobs` processes anything left queued.
Functions may run up to 60 s (`vercel.json`). Request bodies are capped at 4.5 MB on Vercel, so use
`/api/items/upload-url` (direct to R2, up to 5 MB) rather than `/api/items/upload` for large files.

`render.yaml` remains as an alternative host where the worker runs continuously.
