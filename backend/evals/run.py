"""Run an eval set and write per-query results.

  python -m evals.run --set sheet_17|multilingual_153|demo_8 --out PATH [--pace SECONDS] [--base URL --admin-key KEY]

Default: in-process against the configured Atlas (user `eval`, or `demo` for demo_8), ANSWER_WITH_LLM on,
rate limits off. With --base: HTTP against that deployment (llm_calls is null there).
Grade the output with: python -m evals.grade PATH
"""

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

DATA = Path(__file__).parent / "data"
INPUT_MODE = {"sheet_17": "voice", "multilingual_153": "text", "demo_8": "text"}


def _record(q: dict, r: dict, secs: float, llm_calls, error: str | None = None) -> dict:
    return {**q, **({"error": error} if error else {}), "secs": round(secs, 1), "band": r.get("band"), "reason": r.get("reason"),
            "detected": r.get("language"), "answer_text": r.get("answer_text"),
            "speakable_text": r.get("speakable_text"), "llm_calls": llm_calls,
            "results": [{"id": x["item"]["id"], "title": x["item"].get("title"), "doc_type": x["item"].get("doc_type"),
                         "score": x.get("score")} for x in r.get("results", [])]}


async def post_query(c, payload: dict, tries: int = 3, backoff: float = 5.0) -> tuple[dict, str | None]:
    """POST /api/query; retry 429/5xx/exceptions with backoff. Returns (json, error); error is set when the
    final attempt failed (so the row is not silently graded as a normal miss)."""
    err = None
    for n in range(tries):
        try:
            resp = await c.post("/api/query", json=payload)
            if resp.status_code == 429 or resp.status_code >= 500:
                err = f"HTTP {resp.status_code}"
            elif resp.status_code >= 400:
                return {}, f"HTTP {resp.status_code}"
            else:
                return resp.json(), None
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {str(e)[:80]}"
        print("retry", err, flush=True)
        if n < tries - 1:
            await asyncio.sleep(backoff * (n + 1))
    return {}, err


async def main(a) -> None:
    import httpx

    queries = json.load(open(DATA / f"{a.set}.json"))
    gemini = None
    if a.base:
        client = httpx.AsyncClient(base_url=a.base, timeout=120, headers={"X-Admin-Key": a.admin_key or ""})
    else:
        sys.path.insert(0, os.getcwd())
        from app.ai import gemini
        from app.config import get_settings
        from app.main import app

        s = get_settings()
        s.demo_user_id = "demo" if a.set == "demo_8" else "eval"
        s.rate_limit_enabled = False
        s.answer_with_llm = True
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", timeout=120)
    out = []
    async with client as c:
        for i, q in enumerate(queries):
            text = q["query"].replace(" (ask on 1 Dec)", "")
            before = sum(gemini.CALLS.values()) if gemini else None
            t = time.time()
            r, error = await post_query(c, {"text": text, "input_mode": INPUT_MODE[a.set]})
            secs = time.time() - t
            out.append(_record(q, r, secs, sum(gemini.CALLS.values()) - before if gemini else None, error))
            print(f"{q['id']:12} {r.get('language')} {r.get('band')} {[x['item']['id'] for x in r.get('results', [])]} | {r.get('answer_text')}", flush=True)
            json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=1)
            if i < len(queries) - 1:
                await asyncio.sleep(a.pace)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--set", required=True, choices=sorted(INPUT_MODE))
    p.add_argument("--out", required=True)
    p.add_argument("--pace", type=float, default=4.0)
    p.add_argument("--base")
    p.add_argument("--admin-key")
    asyncio.run(main(p.parse_args()))
