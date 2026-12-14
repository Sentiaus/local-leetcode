from fastapi import FastAPI

app = FastAPI(title="local-leetcode")


@app.get("/api/health")
def get_health():
    return {"status": "ok"}
