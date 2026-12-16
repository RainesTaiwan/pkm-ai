# PKM AI

## What it does

PKM AI is a RAG (retrieval-augmented generation) Q&A assistant built on
Google Cloud. It answers questions from my own study notes using Gemini,
and every answer links back to the pages it used.

**Planned features, in order:**
1. Q&A over my notes, with citations
2. Quiz questions generated from the mistakes I've made
3. Study-progress lookup

**Who can use what:** the notes live on my public portfolio site
(raineschen.dev), so anyone can read them. The Q&A calls paid AI services
on every question, so it is limited to my own account through Google sign-in
and an allowlist of Google account IDs.

**Status:** deployment pipeline is done (GitHub Actions → Cloud Run, keyless
auth with Workload Identity Federation). Retrieval is prototyped. The Q&A
itself is being built now.

## Data flow

**Indexing** (runs when the site content changes)

```
site build → corpus.json (text + URL + title + language)
          → split into chunks
          → embeddings (Vertex AI, asia-east1)
          → index file in Cloud Storage
```

**Asking** (runs on every question)

```
[browser]
  1. sign in with Google → ID token
  2. send question + ID token → /ask on Cloud Run
[Cloud Run]
  3. verify the token and the account allowlist
       └─ not allowed → 401/403, no paid service is called
  4. hybrid search: BM25 + vector search, merged with RRF
  5. rerank the top candidates with the Ranking API
  6. Gemini answers from the top chunks only, with links
  ← answer + cited URLs
```

The access check runs on the server before anything else. Search, reranking
and Gemini all cost money per call, so a request that isn't allowed is
rejected before it can create any cost.

## Components and why

- **Index: a JSON file in Cloud Storage, loaded into memory at startup.**
  The notes are only a few thousand chunks, so a file costs almost nothing.
  Vertex AI Vector Search is billed even when nobody uses it, and a Postgres
  database with pgvector has to stay running.
  *Trade-off:* every content change means rebuilding the file, and a cold
  start has to load it first. If the data grows to millions of chunks, I'd
  move to a managed vector database.

- **Owner-only access: public Cloud Run + ID token check in code + account allowlist.**
  This is the route Google's Cloud Run docs give for end users. IAP is listed
  for internal users.
  *Trade-off:* anyone can reach the URL, so the code must reject requests
  before calling anything paid, backed by `--max-instances 1` and a budget alert.

- **Model: Gemini 3.5 Flash-Lite, through the global endpoint.**
  The first pick was Gemini 2.5 Flash, but it was retired on Vertex AI on
  October 20, 2026 and returns 404. Of the two listed replacements,
  3.5 Flash-Lite keeps the same price ($0.30 / $2.50 per 1M tokens);
  3.8 Flash doubles to $1.50 / $7.50 on January 1, 2027.
  *Trade-off:* a lighter model. Once I can measure answer quality (D37),
  I'll test whether a stronger one is worth the cost.

- **Region: asia-east1 (Taiwan) for Cloud Run, storage and embeddings.**
  The Ranking API only offers a global endpoint, and the Gemini call also goes
  through `global`, so rerank and answer generation send text outside Taiwan.
  *Trade-off:* fine for public course notes. Before adding private project
  documents, I need to decide whether to keep reranking or drop it.

## Monthly cost estimate

**Assumptions:** 20 questions a day (600 a month). Each question sends about
3,000 input tokens (question + 5 chunks + instructions) and gets about
500 output tokens back, thinking included.

| Item | Per question | Per month (600) |
|---|---|---|
| Gemini 3.5 Flash-Lite input (3,000 × $0.30/1M) | $0.0009 | $0.54 |
| Gemini 3.5 Flash-Lite output (500 × $2.50/1M) | $0.00125 | $0.75 |
| Rerank (1 query, $1 per 1,000) | $0.001 | $0.60 |
| Embed the question (~30 tokens) | ~$0.000005 | ~$0 |
| Cloud Run (3,000 vCPU-s, free tier is 180,000) | $0 | $0 |
| Cloud Storage (a few MB) | | < $0.001 |
| **Total** | **≈ $0.0032** | **≈ $1.90** |

Re-indexing the whole site: about 210,000 characters (measured). Even at one token per
character, that's about $0.03.

Prices from Google's pricing pages, checked 2026-12-08. The Cloud Run free
tier is shared across the billing account.

## Security

- **No service-account keys anywhere.** GitHub Actions logs in to Google Cloud
  with Workload Identity Federation: GitHub proves who it is with a short-lived
  OIDC token, and only this repository is accepted.
- **Two service accounts, least privilege.** A deployer account for CI and a
  separate runtime account the service runs as, each with only the roles it needs.
- **Secrets stay out of the code.** Secrets live in Secret Manager (stored in
  asia-east1 only) and are injected at runtime with a pinned version; only the
  runtime account can read them. The project ID, WIF provider and deployer
  account are kept in GitHub Actions secrets.
- **Cost guardrails.** `--max-instances 1` caps how many instances can run, and a
  budget alert emails me at 50%, 90% and 100%.
- **Access check first.** The service is public (`--no-invoker-iam-check`), so the
  app checks every `/ask` itself: no or invalid Google ID token → 401, an account
  not on the allowlist → 403, missing sign-in settings → 503. All of this happens
  before anything paid is called. `/health` stays public and calls nothing paid.

## Not built yet

- Quiz questions from my mistakes, study-progress lookup, adding notes
- Private project documents, in a separate index (needs a decision on where text may go,
  since the Ranking API and the Gemini call both use the global endpoint)
- AI-generated text diagrams and data-flow charts to help me remember
- Agent features with Google ADK
- A paid version for other users

## Run locally

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

On a Windows ARM64 machine, create the venv with an **x64** Python (by full
path) and check `python -c "import platform; print(platform.machine())"` prints
`AMD64`: `grpcio` has no ready-made ARM64 package there and pip would try to
compile it.

Set your project ID first (it is never stored in this repo): `$env:GCP_PROJECT = "<project-id>"`.

Ask a question (needs `gcloud auth application-default login`; about $0.002 each):

```
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask `
  -ContentType "application/json" -Body '{"question": "Why does LeetCode 11 move the shorter side?"}'
```

Owner-only access (D34): `/ask` needs a Google ID token from the owner's account.
Set three environment variables before starting the API:

```
$env:OAUTH_CLIENT_ID = "<web client ID>"        # the token's audience must match it
$env:ALLOWED_SUBS = "<your Google account sub>" # comma-separated; sub, not email
$env:ALLOWED_ORIGINS = "http://localhost:5500"  # who may call /ask from a browser
```

Then serve `tools/signin-test.html` with `python -m http.server 5500 -d tools` and
open http://localhost:5500/signin-test.html. Without a token `/ask` returns 401,
with someone else's account 403, and nothing paid runs in either case.

Code layout: `app/search.py` (BM25, cosine, RRF), `app/grounding.py` (rules,
prompt, citation check), `app/rag.py` (the pipeline), `app/clients.py` (the
only file that calls Google Cloud). Tests replace the cloud calls with fakes:
they're stable, run in under a second, and CI needs no Google credentials.
Fakes can't catch a real API changing (like the model retired in D31), so the
real calls are checked by running `/ask` end to end.

## CI/CD

`.github/workflows/ci-cd.yml`: push to `main` → `test` (pytest) → `deploy` to
Cloud Run (`asia-east1`) only if the tests pass.

The deploy sets the sign-in settings from GitHub Actions secrets
(`OAUTH_CLIENT_ID`, `ALLOWED_SUBS`) and allows only https://raineschen.dev to call
`/ask` from a browser. `ALLOWED_SUBS` holds my account and the deployer service
account's unique ID, so CI can get an allowed ID token for the smoke test.
The smoke test then checks `/health`, the CORS preflight from the site, a 401
without a token, and one real question that must come back `found: false`.

The deployer account needs `run.services.setIamPolicy` to turn off the Cloud Run
invoker check; it gets that from a one-permission custom role.

Every push to `main` deploys. The service is only kept running while I'm
practising: afterwards I delete the Cloud Run service, the
`cloud-run-source-deploy` repository and the `run-sources-*` bucket. Commits
that only change docs use `[skip ci]`.
