from fastapi.testclient import TestClient

from app import main
from app.grounding import check_result
from app.rag import Pipeline
from app.search import BM25, rrf, tokenize

CHUNKS = [
    {"title": "LC 11", "url": "https://x/lc11", "text": "move the shorter side", "vector": [1.0, 0.0]},
    {"title": "Queue", "url": "https://x/queue", "text": "first in first out", "vector": [0.0, 1.0]},
    {"title": "Cost", "url": "https://x/cost", "text": "re-index costs about $0.03", "vector": [0.7, 0.7]},
]


def fake_pipeline(answer):
    calls = {}

    def embed(q):
        return [1.0, 0.0]

    def rerank(q, chunks, top_n):
        calls["rerank_titles"] = [c["title"] for c in chunks]
        return list(range(len(chunks)))[:top_n]

    def generate(prompt):
        calls["prompt"] = prompt
        return answer

    return Pipeline(CHUNKS, embed, rerank, generate), calls


def test_tokenize_keeps_codes_and_chinese_bigrams():
    assert tokenize("AGV E1024 先進先出") == ["agv", "e1024", "先進", "進先", "先出"]


def test_bm25_skips_docs_with_no_shared_term():
    assert BM25(["apple pie", "banana"]).rank("apple") == [0]


def test_rrf_rewards_items_high_in_both_lists():
    assert rrf([[1, 0, 2], [1, 2, 0]])[0] == 1


def test_found_answer_returns_cited_urls():
    p, calls = fake_pipeline({"found": True, "answer": "move the shorter one", "citations": [1]})
    out = p.ask("why move the shorter side")
    assert out["found"] is True
    assert out["sources"][0]["url"] == "https://x/lc11"
    assert "[1] LC 11" in calls["prompt"]


def test_not_found_has_no_answer_text():
    p, _ = fake_pipeline({"found": False, "answer": "Paris", "citations": []})
    assert p.ask("capital of France") == {"found": False, "answer": "", "sources": []}


def test_out_of_range_citations_mean_not_found():
    assert check_result({"found": True, "answer": "x", "citations": [0, 9, True]}, CHUNKS)["found"] is False


def test_ask_endpoint_and_validation(monkeypatch):
    p, _ = fake_pipeline({"found": True, "answer": "ok", "citations": [2]})
    monkeypatch.setattr(main, "get_pipeline", lambda: p)
    main.app.dependency_overrides[main.owner_only] = lambda: {"sub": "test"}   # auth is tested in test_auth.py
    c = TestClient(main.app)
    r = c.post("/ask", json={"question": "why move the shorter side"})
    assert r.status_code == 200 and r.json()["found"] is True
    assert c.post("/ask", json={"question": ""}).status_code == 422
    assert c.post("/ask", json={"question": "x" * 501}).status_code == 422
    main.app.dependency_overrides.clear()
