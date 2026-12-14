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
    row = connection.execute(
        "SELECT * FROM questions WHERE slug = ? AND python_starter IS NOT NULL",
        (slug,),
    ).fetchone()
    if row is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Question not found")
    question = dict(row)
    for field in ["topics", "examples", "constraints", "hints", "follow_ups", "skipped_examples"]:
        question[field] = json.loads(question[field])

    test_rows = connection.execute(
        "SELECT id, kind, input, expected, source FROM test_cases WHERE question_id = ? ORDER BY id",
        (question["id"],),
    ).fetchall()
    connection.close()
    question["test_cases"] = []
    for test_row in test_rows:
        test_case = dict(test_row)
        test_case["input"] = json.loads(test_case["input"])
        test_case["expected"] = json.loads(test_case["expected"])
        question["test_cases"].append(test_case)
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
    row = connection.execute(
        "SELECT id, description, python_starter FROM questions WHERE slug = ? AND python_starter IS NOT NULL",
        (slug,),
    ).fetchone()
    if row is None:
        connection.close()
        raise HTTPException(status_code=404, detail="Question not found")
    test_rows = connection.execute(
        "SELECT id, input, expected FROM test_cases WHERE question_id = ? ORDER BY id",
        (row["id"],),
    ).fetchall()
    connection.close()

    test_cases = []
    for test_row in test_rows:
        test_cases.append({
            "id": test_row["id"],
            "input": json.loads(test_row["input"]),
            "expected": json.loads(test_row["expected"]),
        })
    return judge.run_tests(body.code, row["python_starter"], row["description"], test_cases)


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
