# PKM AI

個人筆記問答 AI（GCP：Cloud Run + Vertex AI）。目前為 D23 骨架。

## 本機執行
```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```
