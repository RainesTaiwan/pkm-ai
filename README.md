# PKM AI

個人筆記問答 AI（GCP：Cloud Run + Vertex AI）。目前為 D23 骨架。

## 本機執行
```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## CI/CD
`.github/workflows/ci-cd.yml`：push 到 `main` → `test`（pytest）→ 通過才 `deploy` 到 Cloud Run（`asia-east1`）。

- 驗證：Workload Identity Federation（provider 只接受 `RainesTaiwan/pkm-ai`），GitHub 以短期憑證扮演 `gh-deployer`；repo 內沒有任何金鑰。
- 執行身分：專用 service account `pkm-api`（不用 default compute SA）。
- 機密：Secret Manager `demo-secret`（只存放在 `asia-east1`，只有 `pkm-api` 可讀），以環境變數 `DEMO_SECRET` 注入並固定版本。
- 存取：`--no-allow-unauthenticated`，未帶身分回 403；`--max-instances 1` 限制費用上限。

⚠️ 每次 push 到 `main` 都會部署。練習結束後要刪除 Cloud Run 服務、`cloud-run-source-deploy` repository 和 `run-sources-*` bucket；只改文件時在 commit 訊息加 `[skip ci]`。
