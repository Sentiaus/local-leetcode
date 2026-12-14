import json
import os
import urllib.request
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request

import db
import validate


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


@app.get("/api/questions")
def list_questions():
    connection = db.get_connection()
    rows = connection.execute(
        """
        SELECT slug, frontend_id, title, difficulty, topics, source
        FROM questions
        WHERE python_starter IS NOT NULL
        ORDER BY id
        """
    ).fetchall()
    connection.close()
    questions = []
    for row in rows:
        question = dict(row)
        question["topics"] = json.loads(question["topics"])
        questions.append(question)
    return questions


@app.get("/api/questions/{slug}")
def get_question(slug: str):
    connection = db.get_connection()
    row = connection.execute(
        "SELECT * FROM questions WHERE slug = ? AND python_starter IS NOT NULL",
        (slug,),
    ).fetchone()
    connection.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Question not found")
    question = dict(row)
    for field in ["topics", "examples", "constraints", "hints", "follow_ups"]:
        question[field] = json.loads(question[field])
    return question


@app.post("/api/questions", status_code=201)
async def add_question(request: Request):
    try:
        question = json.loads(await request.body())
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail={"errors": ["File is not valid JSON"]})

    errors = validate.validate_question(question)
    if errors:
        raise HTTPException(status_code=400, detail={"errors": errors})

    connection = db.get_connection()
    existing = connection.execute(
        "SELECT id FROM questions WHERE slug = ?", (question["problem_slug"],)
    ).fetchone()
    if existing is not None:
        connection.close()
        raise HTTPException(
            status_code=409,
            detail={"errors": [f"A question with slug '{question['problem_slug']}' already exists"]},
        )
    db.insert_question(connection, question, "user")
    connection.commit()
    connection.close()
    return {"slug": question["problem_slug"]}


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
