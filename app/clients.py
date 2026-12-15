"""Real cloud calls. Imported only when the app first handles /ask, never in unit tests."""
import json
import os

# The project ID comes from the environment (Cloud Run: set by CI from a secret; locally: $env:GCP_PROJECT).
# It is never written in this public repo.
PROJECT = os.environ.get("GCP_PROJECT", "")
BUCKET = os.environ.get("INDEX_BUCKET", f"{PROJECT}-index")
INDEX_PATH = "index/index.json"
EMBED_REGION = "asia-east1"
LLM_REGION = "global"           # gemini-3.5-flash-lite; gemini-2.5-flash was retired on 2026-10-20
EMBED_MODEL = "gemini-embedding-001"
LLM_MODEL = "gemini-3.5-flash-lite"
RANK_MODEL = "semantic-ranker-default@latest"
DIM = 768


def _require_project():
    if not PROJECT:
        raise RuntimeError("Set the GCP_PROJECT environment variable to your Google Cloud project ID")


def load_chunks():
    """INDEX_FILE (a local copy) wins; otherwise read index.json from Cloud Storage."""
    local = os.environ.get("INDEX_FILE")
    if local:
        with open(local, encoding="utf-8") as f:
            return json.load(f)["chunks"]
    _require_project()
    from google.cloud import storage
    blob = storage.Client(project=PROJECT).bucket(BUCKET).blob(INDEX_PATH)
    return json.loads(blob.download_as_text())["chunks"]


def make_functions():
    _require_project()
    from google import genai
    from google.genai import types
    from google.cloud import discoveryengine_v1 as de

    emb = genai.Client(enterprise=True, project=PROJECT, location=EMBED_REGION)
    llm = genai.Client(enterprise=True, project=PROJECT, location=LLM_REGION)
    ranker = de.RankServiceClient()
    rank_config = ranker.ranking_config_path(project=PROJECT, location="global",
                                             ranking_config="default_ranking_config")

    def embed(text):
        cfg = types.EmbedContentConfig(task_type="RETRIEVAL_QUERY", output_dimensionality=DIM)
        return emb.models.embed_content(model=EMBED_MODEL, contents=[text], config=cfg).embeddings[0].values

    def rerank(question, chunks, top_n):
        records = [de.RankingRecord(id=str(i), title=c["title"], content=c["text"]) for i, c in enumerate(chunks)]
        resp = ranker.rank(request=de.RankRequest(ranking_config=rank_config, model=RANK_MODEL,
                                                  top_n=top_n, query=question, records=records))
        return [int(r.id) for r in resp.records]

    def generate(prompt):
        from .grounding import RULES, SCHEMA
        cfg = types.GenerateContentConfig(system_instruction=RULES, response_mime_type="application/json",
                                          response_schema=SCHEMA, temperature=0)
        return json.loads(llm.models.generate_content(model=LLM_MODEL, contents=prompt, config=cfg).text)

    return embed, rerank, generate
