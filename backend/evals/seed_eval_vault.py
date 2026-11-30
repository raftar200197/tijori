"""Recreate the eval vault (user `eval`) from the production items. Idempotent.

  python -m evals.seed_eval_vault

Copies each production item to _id eval_TJ-0xx with user_id "eval" and rewrites its search chunks.
TJ-005 is two screenshots; the second is eval_TJ-005b (the grader counts it as TJ-005).
"""

import asyncio
import os
import sys

SOURCE = {
    "TJ-001": "itm_8800dc1627f8", "TJ-002": "itm_706c06de6b83", "TJ-003": "itm_044e92636ae4",
    "TJ-004": "itm_ea83386278ff", "TJ-005": "itm_208b4d105cb9", "TJ-005b": "itm_b133ae3c9e25",
    "TJ-006": "itm_374e13a8acb0", "TJ-007": "itm_d42cec6ff52b", "TJ-008": "itm_22b22ddcd707",
    "TJ-009": "itm_aec6f9756419", "TJ-010": "itm_71153ed8c27f", "TJ-011": "itm_7fa6ff31dc1a",
    "TJ-012": "itm_f12e5e6ed79f",
}


async def main() -> None:
    sys.path.insert(0, os.getcwd())
    from app.db import get_db
    from app.services.worker import write_chunks

    db = get_db()
    for tag, src in SOURCE.items():
        doc = await db.items.find_one({"_id": src})
        if doc is None:
            raise SystemExit(f"production item {src} ({tag}) not found")
        doc = {**doc, "_id": f"eval_{tag}", "user_id": "eval"}
        await db.items.replace_one({"_id": doc["_id"]}, doc, upsert=True)
        await write_chunks(db, doc)
        print("seeded", doc["_id"])


if __name__ == "__main__":
    asyncio.run(main())
