"""Generate a Postman v2.1 collection for the Tijori API, with example responses
captured from the live backend. Usage: python make_postman.py <base_url> <out_file>"""

import json
import re
import sys
import uuid

import httpx

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
import os

# Set ADMIN_KEY in the environment: dev endpoints need it, and it skips rate limits.
http = httpx.Client(base_url=BASE, timeout=60, headers={"X-Admin-Key": os.environ.get("ADMIN_KEY", "")})

JSON_H = [{"key": "Content-Type", "value": "application/json"}]


def call(method, path, body=None):
    r = http.request(method, path, json=body)
    try:
        data = r.json()
    except ValueError:
        data = None
    return r.status_code, data


def trim_items(data, n=2):
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data = {**data, "items": data["items"][:n]}
    return data


def scrub(data):
    """Remove signed URLs / account ids from captured examples."""
    s = json.dumps(data, ensure_ascii=False)
    s = re.sub(r'https://[0-9a-f]{32}\.r2\.cloudflarestorage\.com/[^"]*',
               "https://<account>.r2.cloudflarestorage.com/tijori/uploads/...?X-Amz-Signature=...", s)
    return json.loads(s)


STATUS_TEXT = {422: "Unprocessable Entity", 429: "Too Many Requests", 200: "OK", 201: "Created", 202: "Accepted", 204: "No Content", 400: "Bad Request",
               404: "Not Found", 413: "Payload Too Large", 415: "Unsupported Media Type", 503: "Service Unavailable"}


def example(name, req, code, data):
    return {
        "name": name, "originalRequest": req, "status": STATUS_TEXT.get(code, ""), "code": code,
        "_postman_previewlanguage": "json", "header": [{"key": "Content-Type", "value": "application/json"}],
        "body": json.dumps(scrub(data), indent=2, ensure_ascii=False) if data is not None else "",
    }


def url(path, query=None):
    raw = "{{baseUrl}}" + path
    u = {"raw": raw + ("?" + "&".join(f"{k}={v}" for k, v in query) if query else ""),
         "host": ["{{baseUrl}}"], "path": [p for p in path.strip("/").split("/")]}
    if query:
        u["query"] = [{"key": k, "value": v} for k, v in query]
    return u


def raw_json(body):
    return {"mode": "raw", "raw": json.dumps(body, indent=2, ensure_ascii=False),
            "options": {"raw": {"language": "json"}}}


def tests(lines):
    return [{"listen": "test", "script": {"type": "text/javascript", "exec": lines}}]


def req(name, method, path, desc, body=None, query=None, form=None, headers=None, events=None, examples=()):
    r = {"method": method, "header": headers if headers is not None else (JSON_H if body is not None else []),
         "url": url(path, query), "description": desc}
    if body is not None:
        r["body"] = raw_json(body)
    if form is not None:
        r["body"] = {"mode": "formdata", "formdata": form}
    item = {"name": name, "request": r, "response": [example(n, r, c, d) for n, c, d in examples]}
    if events:
        item["event"] = events
    return item


# ── capture live examples ─────────────────────────────────────────────────────
_, health = call("GET", "/api/health")
_, status = call("GET", "/api/dev/status")
c_up, up = call("POST", "/api/items/upload-url", {"filename": "ticket.jpg", "mime_type": "image/jpeg", "size_bytes": 482133})
c_big, big = call("POST", "/api/items/upload-url", {"filename": "scan.pdf", "mime_type": "application/pdf", "size_bytes": 6000000})
c_type, badtype = call("POST", "/api/items/upload-url", {"filename": "a.zip", "mime_type": "application/zip", "size_bytes": 1000})
# Examples use demo data only: never capture items users saved themselves.
from datetime import datetime as _dt
import sys as _sys
_sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), ".."))
from app.seed import demo_items as _demo_items
DEMO_TITLES = {d["ex"]["title"] for d in _demo_items(_dt.now())}
_, _all = call("GET", "/api/items?limit=100")
_demo = [i for i in _all["items"] if i["title"] in DEMO_TITLES]
items = {"items": _demo[:2], "next_cursor": "2026-11-30T05:00:00+00:00"}
first = next(i for i in _demo if i["doc_type"] == "movie_ticket")
_, item = call("GET", f"/api/items/{first['id']}")
pan = next(i for i in _demo if i["doc_type"] == "pan_card")
grocery = next(i for i in _demo if i["doc_type"] == "grocery_list")

c_text, text_item = call("POST", "/api/items", {"text": "Gym locker code is 2219. Locker number 41.",
                                                "source": "manual", "context_text": "Gym locker"})
call("DELETE", f"/api/items/{text_item['item']['id']}")

_, q_med = call("POST", "/api/query", {"text": "Is weekend ki movie ka ticket dikhao", "input_mode": "voice", "language": "hi-IN"})
_, q_follow = call("POST", "/api/query", {"text": "Saturday wala", "session_id": q_med["session_id"], "input_mode": "voice"})
_, q_high = call("POST", "/api/query", {"text": "Saturday ki movie ticket", "input_mode": "text"})
_, q_pan = call("POST", "/api/query", {"text": "Mera PAN number kya hai", "input_mode": "voice"})
_, q_low = call("POST", "/api/query", {"text": "Train ticket dikhao", "input_mode": "voice"})
_, q_unclear = call("POST", "/api/query", {"text": "", "input_mode": "voice"})
_, q_next = call("POST", f"/api/query/{q_med['query_id']}/next", {"rejected_item_id": q_med["results"][0]["item"]["id"]})
http.post(f"/api/query/{q_med['query_id']}/feedback", json={"item_id": q_med["results"][1]["item"]["id"], "action": "selected"})
_, sessions = call("GET", "/api/sessions?limit=2")
_own = {q_med["session_id"], q_high["session_id"], q_pan["session_id"], q_low["session_id"], q_unclear["session_id"]}
sessions = {"sessions": [x for x in sessions["sessions"] if x["id"] in _own][:2], "next_cursor": None}
_, session = call("GET", f"/api/sessions/{q_med['session_id']}")
_, settings = call("GET", "/api/settings")
c404, e404 = call("GET", "/api/items/itm_doesnotexist")
c422, e422 = call("POST", "/api/query", {})

# ── collection ────────────────────────────────────────────────────────────────
SAVE_ITEM = ["const r = pm.response.json();", "if (r.item) pm.collectionVariables.set('itemId', r.item.id);"]
SAVE_QUERY = ["const r = pm.response.json();",
              "pm.collectionVariables.set('queryId', r.query_id);",
              "pm.collectionVariables.set('sessionId', r.session_id);",
              "if (r.results && r.results.length) pm.collectionVariables.set('resultItemId', r.results[0].item.id);"]

dump = [
    req("1. Get upload URL", "POST", "/api/items/upload-url",
        "Step 1 of a file save. Validates size (≤ 5 MB → else 413 with a friendly message to show) and type "
        "(image/jpeg, image/png, image/webp, application/pdf → else 415). Returns a presigned URL; the app then PUTs the file bytes to it "
        "directly (step 2), with the same Content-Type.",
        body={"filename": "ticket.jpg", "mime_type": "image/jpeg", "size_bytes": 482133},
        events=tests(["const r = pm.response.json();", "if (r.upload_url) {",
                      "  pm.collectionVariables.set('uploadUrl', r.upload_url);",
                      "  pm.collectionVariables.set('fileKey', r.file_key);", "}"]),
        examples=[("200 OK", c_up, up), ("413 File too large", c_big, big), ("415 Unsupported type", c_type, badtype)]),
    req("2. Upload file to storage (PUT)", "PUT", "",
        "Step 2: PUT the raw file bytes to `upload_url` from step 1. Not an API call: it goes straight to "
        "Cloudflare R2. Set Content-Type to the same mime_type. Expect 200 with an empty body.\n\n"
        "In Postman: Body → binary → pick a file.",
        headers=[{"key": "Content-Type", "value": "image/jpeg"}]),
    req("3. Create item from uploaded file", "POST", "/api/items",
        "Step 3: register the uploaded file. Returns 202 with `status: \"processing\"`. Show the item as saved, "
        "then poll **Get item** every ~2 s until `status` is `ready` or `failed`. "
        "`context_text` is the optional note the user types or speaks (transcribe it first with /voice/transcribe).",
        body={"file_key": "{{fileKey}}", "mime_type": "image/jpeg", "filename": "ticket.jpg",
              "source": "app", "context_text": "Saturday movie with Riya"},
        events=tests(SAVE_ITEM)),
    req("Create item from text", "POST", "/api/items",
        "Save pasted/shared text. Send exactly one of `file_key`, `text` or `url`.",
        body={"text": "Gym locker code is 2219. Locker number 41.", "source": "manual", "context_text": "Gym locker"},
        events=tests(SAVE_ITEM), examples=[("202 Accepted", c_text, text_item)]),
    req("Create item from link", "POST", "/api/items",
        "Save a shared link. The backend fetches and reads the page.",
        body={"url": "https://example.com/recipes/paneer-butter-masala", "source": "chrome",
              "context_text": "Try this for Sunday lunch"},
        events=tests(SAVE_ITEM)),
    req("Upload file in one call (multipart)", "POST", "/api/items/upload",
        "Alternative to steps 1–3: multipart upload in one request. Simpler for the share sheet, but Vercel caps "
        "request bodies at 4.5 MB, so prefer the presigned flow for files near 5 MB.",
        headers=[], form=[{"key": "file", "type": "file", "src": []},
                          {"key": "source", "value": "whatsapp", "type": "text"},
                          {"key": "context_text", "value": "Mom sent this grocery list", "type": "text"}],
        events=tests(SAVE_ITEM)),
    req("List items (Dump tab)", "GET", "/api/items",
        "Newest first. Group by `created_at` into Today / Yesterday / This week / Earlier on the client. "
        "Paginate with `cursor` = the previous response's `next_cursor` (null = no more). Each row: "
        "`thumbnail_url`, `title`, `tags`, `created_at`. For sensitive fields show `masked_value`.",
        query=[("limit", "30")], examples=[("200 OK (trimmed to 2 items)", 200, trim_items(items))]),
    req("Get item", "GET", "/api/items/{{itemId}}",
        "Detail bottom sheet, and the status poll after saving. `status`: processing | ready | failed. "
        "Fields with `sensitive: true` (PAN, passwords) should be masked by default with a reveal + Copy button. "
        "`checklist` (grocery lists) renders as a checklist; `bullets` (whiteboards) as a summary.",
        examples=[("404 Not found", c404, e404), ("200 Ticket", 200, item), ("200 PAN card (sensitive field)", 200, pan),
                  ("200 Grocery list (checklist)", 200, grocery)]),
    req("Open original file", "GET", "/api/items/{{itemId}}/file",
        "Original image/PDF. Redirects (302) to a short-lived storage URL; use it directly as an <img>/<iframe> "
        "src or open it. Also used for Share."),
    req("Thumbnail", "GET", "/api/items/{{itemId}}/thumbnail", "JPEG thumbnail (images only). 302 redirect."),
    req("Delete item", "DELETE", "/api/items/{{itemId}}", "Deletes the item, its file and its search index. 204."),
]

voice = [
    req("Transcribe speech", "POST", "/api/voice/transcribe",
        "Send the recording (stop after 1.5 s silence or 15 s): audio/webm (Chrome) or audio/mp4 (Safari) as recorded; "
        "the filename is ignored. "
        "Show `transcript` as editable text; auto-submit it to /query after 2 s unless edited. Pass `language` "
        "on to /query. `error: \"unclear_speech\"` means nothing was heard: ask the user to repeat.",
        headers=[], form=[{"key": "audio", "type": "file", "src": []},
                          {"key": "language_hint", "value": "", "type": "text", "disabled": True,
                           "description": "optional, e.g. hi-IN; omit for auto-detect"}],
        examples=[("200 OK", 200, {"transcript": "Mera PAN number kya hai?", "language": "hi-IN", "confidence": 1.0}),
                  ("200 Unclear", 200, {"transcript": "", "language": None, "confidence": None, "error": "unclear_speech"})]),
    req("Speak answer", "POST", "/api/voice/speak",
        "Text-to-speech. Send the query response's `speakable_text` (never `answer_text`) and `language`. "
        "Returns audio/mpeg bytes: play them with an <audio> element / blob URL. Skip when voice is disabled in "
        "settings or `speakable_text` is empty. Text containing a PAN/Aadhaar number is refused with 400.",
        body={"text": "Saturday PVR Forum Mall ya Sunday INOX Garuda Mall?", "language": "hi-IN"}),
]

retrieve = [
    req("Query", "POST", "/api/query",
        "The core call. Pass `session_id` from the previous response to continue a conversation (null starts a "
        "new one).\n\n**band**\n- `high`: one result. Show its original file prominently + facts; speak `speakable_text`.\n"
        "- `medium`: up to 3 results; ask the user to pick (voice or tap). A spoken pick is just another /query "
        "with the same `session_id`.\n- `low`: no results; show `answer_text`. `reason` is one of no_items_of_type, "
        "no_match, still_processing, unclear_speech.\n\n`score` (0–100) feeds the \"92% match\" label when "
        "settings.show_confidence is true. `answer_text`/`speakable_text` are ≤ 15 words in the user's language.",
        body={"text": "Is weekend ki movie ka ticket dikhao", "session_id": None, "language": "hi-IN", "input_mode": "voice"},
        events=tests(SAVE_QUERY),
        examples=[("medium: choose one", 200, q_med), ("high: single match", 200, q_high),
                  ("high: sensitive (PAN shown, not spoken)", 200, q_pan),
                  ("follow-up in same session", 200, q_follow),
                  ("low: no items of type", 200, q_low), ("low: unclear speech", 200, q_unclear),
                  ("422 Missing text", c422, e422),
                  ("429 Rate limited", 429, {"error": "rate_limited",
                                             "message": "Too many requests. Please wait a moment and try again.",
                                             "retry_after": 27})]),
    req("Not this (next match)", "POST", "/api/query/{{queryId}}/next",
        "User rejected a result: returns the next best candidate from the same query (same response shape as "
        "/query). Records a `rejected` action in History.",
        body={"rejected_item_id": "{{resultItemId}}"}, examples=[("200 OK", 200, q_next)]),
    req("Feedback", "POST", "/api/query/{{queryId}}/feedback",
        "Log what the user did with a result, for History. action: selected | rejected | opened | copied | shared. 204.",
        body={"item_id": "{{resultItemId}}", "action": "copied"}),
]

history = [
    req("List sessions", "GET", "/api/sessions", "History icon: past retrieval sessions, most recent first.",
        query=[("limit", "20")], examples=[("200 OK", 200, sessions)]),
    req("Get session", "GET", "/api/sessions/{{sessionId}}",
        "All turns in a session with their bands, scores, shown results and user actions.",
        examples=[("200 OK", 200, session)]),
    req("New session", "POST", "/api/sessions", "Optional: start an empty conversation (e.g. a \"New chat\" button).",
        events=tests(["pm.collectionVariables.set('sessionId', pm.response.json().id);"])),
]

settings_reqs = [
    req("Get settings", "GET", "/api/settings", "Load on app start.", examples=[("200 OK", 200, settings)]),
    req("Update settings", "PATCH", "/api/settings", "Send only the fields that change. Returns all settings.",
        body={"voice_enabled": True, "show_confidence": True, "preferred_language": "hi-IN"}),
]

ADMIN_H = [{"key": "X-Admin-Key", "value": "{{adminKey}}"}]

dev = [
    req("Health", "GET", "/api/health", "Liveness check.", examples=[("200 OK", 200, health)]),
    req("Integration status", "GET", "/api/dev/status", "Which services are configured and working.", headers=ADMIN_H,
        examples=[("200 OK", 200, status)]),
    req("Seed demo data", "POST", "/api/dev/seed",
        "Resets the demo vault to the 18 demo items (6 scenarios + second Sunday ticket + 10 unrelated). "
        "`reset: true` deletes existing items and history first.",
        body={"reset": True, "process_with_ai": False}, headers=JSON_H + ADMIN_H),
    req("Process queued items", "POST", "/api/dev/run-jobs",
        "Safety net: processes anything still queued. Normally not needed (polling Get item processes it).",
        query=[("limit", "5")], headers=ADMIN_H),
]

collection = {
    "info": {
        "_postman_id": str(uuid.uuid4()),
        "name": "Tijori API",
        "description": (
            "Backend for Tijori, the voice-first personal vault.\n\n"
            "Set `baseUrl` (collection variables) to the backend. Requests save ids they return (`itemId`, "
            "`queryId`, `sessionId`, `resultItemId`, `fileKey`, `uploadUrl`) into collection variables, so you "
            "can run them in order. Example responses were captured from the live API.\n\n"
            "No auth: every request acts as the demo user. All bodies are JSON unless noted.\n\n"
            "Typical flows\n"
            "- Save a file: Get upload URL → PUT file → Create item → poll Get item until ready\n"
            "- Ask by voice: Transcribe → Query → Speak (speakable_text) → Feedback / Not this\n"
            "- Dump tab: List items → Get item → Open file / Delete\n\n"
            "Errors: every non-2xx response is {\"error\": \"<code>\", \"message\": \"<text to show the user>\"}, "
            "sometimes with extras (max_bytes on 413, retry_after on 429, fields on 422).\n\n"
            "Protection (until sign-in exists)\n"
            "- /api/dev/* needs header X-Admin-Key: {{adminKey}} (set the adminKey variable; never ship it in the app).\n"
            "- Per-IP rate limits return 429 rate_limited with retry_after seconds and a Retry-After header."
        ),
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "item": [
        {"name": "Dump (save & browse)", "item": dump},
        {"name": "Voice", "item": voice},
        {"name": "Retrieve", "item": retrieve},
        {"name": "History", "item": history},
        {"name": "Settings", "item": settings_reqs},
        {"name": "Dev & health", "item": dev},
    ],
    "variable": [
        {"key": "baseUrl", "value": BASE},
        {"key": "itemId", "value": first["id"]},
        {"key": "queryId", "value": q_med["query_id"]},
        {"key": "sessionId", "value": q_med["session_id"]},
        {"key": "resultItemId", "value": q_med["results"][0]["item"]["id"]},
        {"key": "fileKey", "value": ""},
        {"key": "uploadUrl", "value": ""},
        {"key": "adminKey", "value": "", "description": "ADMIN_KEY from backend/.env (do not commit a value)"},
    ],
}
# The PUT-to-storage request targets the presigned URL, not baseUrl.
put = dump[1]["request"]
put["url"] = {"raw": "{{uploadUrl}}", "host": ["{{uploadUrl}}"]}
put["body"] = {"mode": "file", "file": {}}

with open(OUT, "w") as f:
    json.dump(collection, f, indent=2, ensure_ascii=False)
print("requests:", sum(len(g["item"]) for g in collection["item"]),
      "| examples:", sum(len(i["response"]) for g in collection["item"] for i in g["item"]))
