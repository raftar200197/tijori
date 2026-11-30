from evals.grade import grade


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


def test_grade_counts_errors():
    row = {"id": "Q1", "query": "x", "expected_items": "None", "tier": "Low", "band": None, "results": [],
           "secs": 1.0, "llm_calls": 0, "error": "HTTP 503"}
    assert grade([row])["errors"] == 1


def test_post_query_retries_then_records_error():
    import asyncio

    from evals.run import post_query

    class R:
        def __init__(self, code): self.status_code = code
        def json(self): return {"band": "high"}

    class C:
        def __init__(self, codes): self.codes = list(codes); self.n = 0
        async def post(self, *a, **k):
            self.n += 1
            return R(self.codes.pop(0))

    c = C([503, 429, 200])
    assert asyncio.run(post_query(c, {}, backoff=0)) == ({"band": "high"}, None)
    assert c.n == 3
    c = C([500, 500, 500])
    r, err = asyncio.run(post_query(c, {}, backoff=0))
    assert r == {} and err == "HTTP 500"
