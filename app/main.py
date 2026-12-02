"""PKM AI API（D23 骨架）"""
import os
from fastapi import FastAPI

app = FastAPI(title="PKM AI")

@app.get("/health")
def health():
    # 只回報「有沒有讀到 secret」，絕不回傳 secret 的內容
    return {"status": "ok", "secret_loaded": bool(os.environ.get("DEMO_SECRET"))}
