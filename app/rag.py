"""The /ask pipeline: hybrid search -> rerank -> grounded answer.

Cloud calls are passed in as plain functions, so tests can swap them for fakes:
  embed(text) -> vector          Vertex AI embeddings, asia-east1
  rerank(question, chunks, top_n) -> [index into chunks]   Ranking API, global
  generate(prompt) -> dict       Gemini, global, JSON only
"""
from .grounding import build_prompt, check_result
from .search import BM25, rrf, vector_rank

CANDIDATES = 20   # stage 1: how many hybrid results go to the reranker
TOP_N = 5         # stage 2: how many reranked chunks go to Gemini


class Pipeline:
    def __init__(self, chunks, embed, rerank, generate):
        self.chunks = chunks
        self.bm25 = BM25([c["text"] for c in chunks])
        self.vecs = [c["vector"] for c in chunks]
        self.embed, self.rerank, self.generate = embed, rerank, generate

    def retrieve(self, question):
        qvec = self.embed(question)
        hybrid = rrf([self.bm25.rank(question), vector_rank(qvec, self.vecs)])[:CANDIDATES]
        cands = [self.chunks[i] for i in hybrid]
        order = self.rerank(question, cands, TOP_N)
        return [cands[i] for i in order[:TOP_N]]

    def ask(self, question):
        top = self.retrieve(question)
        raw = self.generate(build_prompt(question, top))
        return check_result(raw, top)
