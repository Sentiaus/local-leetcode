import json
import os
import urllib.request
from contextlib import asynccontextmanager

from fastapi import FastAPI

import db


@asynccontextmanager
async def lifespan(app):
    connection = db.get_connection()
    db.create_tables(connection)
    db.import_bank(connection)
    connection.close()
    yield


app = FastAPI(title="local-leetcode", lifespan=lifespan)


@app.get("/api/health")
def get_health():
    return {"status": "ok"}


@app.get("/api/llm/ping")
def ping_llm():
    url = os.environ["LLM_URL"].rstrip("/") + "/chat/completions"
    body = {
        "model": os.environ["LLM_MODEL"],
        "messages": [{"role": "user", "content": "Reply with the single word: pong"}],
        "max_tokens": 10,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.load(response)
    return {
        "model": os.environ["LLM_MODEL"],
        "reply": result["choices"][0]["message"]["content"],
    }
