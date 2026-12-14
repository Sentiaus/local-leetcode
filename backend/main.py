import json
import os
import urllib.request
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

import db
import judge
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
    question = db.get_question_by_slug(connection, slug)
    if question is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Question not found")
    question["test_cases"] = db.get_test_cases(connection, question["id"])
    connection.close()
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
    result = db.add_question(connection, question, "user")
    connection.commit()
    connection.close()
    if result is None:
        raise HTTPException(
            status_code=409,
            detail={"errors": [f"A question with slug '{question['problem_slug']}' already exists"]},
        )
    return {
        "slug": question["problem_slug"],
        "tests_added": result["tests_added"],
        "skipped_examples": result["skipped_examples"],
    }


class RunRequest(BaseModel):
    code: str


@app.post("/api/questions/{slug}/run")
def run_question_tests(slug: str, body: RunRequest):
    connection = db.get_connection()
    question = db.get_question_by_slug(connection, slug)
    if question is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Question not found")
    test_cases = db.get_test_cases(connection, question["id"])
    connection.close()
    return judge.run_tests(body.code, question["python_starter"], question["description"], test_cases)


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
